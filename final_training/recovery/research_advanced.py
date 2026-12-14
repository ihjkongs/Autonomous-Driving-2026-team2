"""Separate alternate-loop and traffic diagnostics, conditional on basic qualification."""
import json
import math
from pathlib import Path

import cv2
import numpy as np
import yaml

from common import atomic_json, sha
from preview_dead_end_maps import draw_tube, pixels, rounded_loop
from recovery.control import SignedLimiter, arc_increment
from recovery.maps import freeze_assets, topology


def alternate_maps(source, output, count, seed):
    rng = np.random.default_rng(seed)
    output.mkdir()
    original = source/'recovery_dev_01'
    md = yaml.safe_load((original/'recovery_dev_01_map.yaml').read_text())
    shape = cv2.imread(str(original/md['image']), cv2.IMREAD_GRAYSCALE).shape
    floor = json.loads((original/'design.json').read_text())['reference_width_m']
    records = []
    for i in range(count):
        for _ in range(400):
            x0, x1 = rng.uniform(.55,.95), rng.uniform(16.7,17.15)
            top, bot = rng.uniform(.95,1.25), rng.uniform(-5.2,-4.95)
            a,b = rng.uniform(3.2,4.0),rng.uniform(6.8,7.6)
            c,d = rng.uniform(12.,13.),rng.uniform(8.6,9.4)
            high,low = top-rng.uniform(1.65,1.95),bot+rng.uniform(1.60,1.95)
            vertices = [(x0,top),(a,top),(a,high),(b,high),(b,top),(x1,top),
                        (x1,bot),(c,bot),(c,low),(d,low),(d,bot),(x0,bot)]
            radius = float(rng.uniform(.69,.81))
            if min(math.dist(v, vertices[j-1]) for j, v in enumerate(vertices)) <= 2*radius+.06:
                continue
            route, corners = rounded_loop(vertices,radius)
            base = np.zeros(shape,np.uint8)
            draw_tube(base,np.r_[route,route[:1]],float(rng.uniform(1.03,1.13)),md)
            if topology(base)!=(1,1):
                continue
            image = base.copy()
            branches=[]
            # Try extensions at ends of the longest incoming straights first.
            straight = [np.linalg.norm(np.asarray(q['entry'])-corners[j-1]['exit'])
                        for j,q in enumerate(corners)]
            for j in np.argsort(straight)[::-1]:
                corner=corners[int(j)]
                mouth=np.asarray(corner['entry'])
                direction=np.asarray(corner['incoming'])
                for length in rng.uniform(1.55,2.55,12):
                    tip=mouth+direction*length
                    path=np.linspace(mouth,tip,48)
                    coords=pixels(path,md,len(image))
                    if (coords.min()<12 or coords[:,0].max()>=image.shape[1]-12 or
                            coords[:,1].max()>=image.shape[0]-12):
                        continue
                    far=coords[np.linalg.norm(path-mouth,axis=1)>radius+.70]
                    if not len(far) or image[far[:,1],far[:,0]].any():
                        continue
                    proposed=image.copy()
                    draw_tube(proposed,path,1.02,md)
                    beyond=pixels([tip+.72*direction],md,len(image))[0]
                    if (not 0<=beyond[0]<image.shape[1] or not 0<=beyond[1]<image.shape[0]
                            or proposed[beyond[1],beyond[0]] or topology(proposed)!=(1,1)):
                        continue
                    image=proposed
                    branches.append(dict(id=f'D{len(branches)+1}',mouth=mouth.tolist(),tip=tip.tolist(),
                                         direction=direction.tolist(),length_m=float(length),nominal_width_m=1.02,
                                         incoming_straight_m=float(straight[j]),terminal_wall_checked=True,
                                         correct_exit=corner['exit']))
                    break
                if len(branches)>=3:
                    break
            if len(branches)<2:
                continue
            px=pixels(route,md,len(image))
            width=cv2.distanceTransform(image,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)*md['resolution']
            widths=width[px[:,1],px[:,0]]
            if 2*widths.min()<floor:
                continue
            break
        else:
            raise ValueError(f'Alternate cycle #{i+1} failed geometry validation')
        name=f'recovery_dev_alternate_{i+1:02d}'
        d=output/name
        d.mkdir()
        png=d/f'{name}_map.png'
        cv2.imwrite(str(png),image)
        (d/f'{name}_map.yaml').write_text(yaml.safe_dump(dict(md,image=png.name),sort_keys=False))
        np.savetxt(d/f'{name}_centerline.csv',np.c_[route,widths,widths],delimiter=',',fmt='%.6f')
        row=dict(name=name,split='dev',branches=branches,image_sha256=sha(png),
                 minimum_width_m=float(2*widths.min()),reference_width_m=floor,free_components=1,
                 infield_holes=1,layout='opposed infield hairpins with long outside straights',seed=seed)
        records.append(row)
        atomic_json(d/'design.json',row)
    atomic_json(output/'manifest.json',dict(seed=seed,maps=records,scope='separate alternate dev geometry'))
    return records,freeze_assets(output)


class Traffic:
    """Opposing car is driven by its own centerline teacher. Ego receives only its scan."""
    def __init__(self, sim, route, mode, rng):
        self.route,self.mode=route,mode
        self.teacher=sim.Teacher(route,sim.PLANTS['nominal'],4.)
        self.limiter=SignedLimiter()
        self.speed=float(rng.uniform(1.10,1.45))
        self.initial_gap = 3. if mode=='pass' else 5.
        self.previous=0.
        self.progress=0.
        self.best_margin=100.
        self.passed=False
        self.offset=0.
        self.pass_space=False

    def poses(self, ego_position, ego_yaw):
        phase=self.route.project(ego_position)[0]
        if self.mode=='pass':
            for q in np.linspace(0.,self.route.length,120,endpoint=False):
                samples=q+np.linspace(0.,9.,36)
                _,_,k=self.route.at(samples)
                if abs(self.route.curvature[k]).max()<.30 and self.route.body_margin(samples,-.34)>.06:
                    phase=float(q)
                    ego_position,ego_yaw,_=self.route.at(phase)
                    self.offset=.22
                    self.pass_space=True
                    break
            if not self.pass_space:
                raise ValueError('No validated 9m passing corridor on this map')
        self.teacher.base_offset=self.offset
        self.teacher.offset=self.offset
        self.previous=(phase+self.initial_gap)%self.route.length
        p,yaw,_=self.route.at(self.previous,self.offset)
        return np.array([[*ego_position,ego_yaw],[*p,yaw]]), phase

    def command(self, state, now):
        phase,lat,_=self.route.project(state[:2],self.previous)
        steer,speed=self.teacher.act(state,phase,lat)
        cap = self.speed
        if 4.<now<7. and self.mode in ('brake','stop'):
            cap=0. if self.mode=='stop' else .3
        return [steer,self.limiter.step(min(cap,speed),float(state[3]))]

    def measure(self, ego, other, ego_progress):
        import shapely
        local=np.array([[-.285,-.145],[.285,-.145],[.285,.145],[-.285,.145]])
        def rectangle(state):
            c,s=math.cos(state[4]),math.sin(state[4])
            return shapely.Polygon(local@np.array([[c,s],[-s,c]])+state[:2])
        distance=float(rectangle(ego).distance(rectangle(other)))
        self.best_margin=min(self.best_margin,distance)
        phase=self.route.project(other[:2],self.previous)[0]
        self.progress+=arc_increment(phase,self.previous,self.route.length)
        self.previous=phase
        self.passed=self.passed or (ego_progress-self.progress-self.initial_gap>.90 and self.best_margin>0.)
        return distance


def advanced_trial(research, artifact, number, seen):
    if 'alternate' not in seen:
        seen.add('alternate')
        name, payload=research.stage(f'r{number:02d}_alternate','evaluate','--split','dev','--maps-per-split',5,
            '--branches-per-map',5,'--include-normal','--alternate-layout','--stress-seed',97012,
            '--laps',5,'--seconds',300,'--trace-controls','--policy',artifact,limit=540)
        result=f'별도 양쪽 헤어핀 dev 구조 평가 `{name}`, 결과 {payload.get("outcomes", "미완료")}\n'
        (research.root/'advanced.json').write_text(result)
        return True
    for mode in ('follow','brake','stop','pass'):
        if mode in seen:
            continue
        seen.add(mode)
        name,payload=research.stage(f'r{number:02d}_traffic_{mode}','evaluate','--split','dev','--maps-per-split',5,
            '--branches-per-map',5,'--include-normal','--scenario','normal','--traffic',mode,
            '--seconds',90,'--trace-controls','--policy',artifact,limit=240)
        with (research.root/'advanced.json').open('a') as fh:
            fh.write(f'상대차 {mode} 평가 `{name}`, 결과 {payload.get("outcomes","미완료")}, 추월 {payload.get("traffic_passes",0)}건. LiDAR 외형과 0.57×0.29m 충돌 차체를 별도로 사용했다.\n')
        return True
    return False
