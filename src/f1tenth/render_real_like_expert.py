"""Replay a frozen real-like expert episode and render an audited video.

Uses the same rollout and frozen plant as the speed experiment. The optional
observer records actual simulation states; visualization never drives the car.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess

import cv2
import imageio_ffmpeg
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Polygon
import numpy as np
from PIL import Image
from ruamel.yaml import YAML

from train_response_policy import ROOT,REPO
from utils.response_rollouts import rollout,make_job


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def capture(directory,seed):
    frozen_file=ROOT/'results/response_speed_routes_20261204/frozen_teacher.json'
    plant_file=REPO/'reports/data/model9_independent_raw8_erpm_response_20261204/plant.json'
    reference_file=ROOT/'results/response_speed_routes_20261204/final/raw8_erpm/race_lat6_rates3.json'
    frozen=json.loads(frozen_file.read_text());plant=json.loads(plant_file.read_text())
    reference=next(row for row in json.loads(reference_file.read_text()) if row['seed']==seed)
    if reference['parameters']!=plant['parameters']:
        raise ValueError('Reference episode does not use the frozen ERPM response')
    frames=[]
    result=rollout(make_job(seed,plant['parameters'],frozen['teacher'],5,
        jitter=True,speed_cap=8.),on_step=frames.append)
    exact=(reference['outcome']==result['outcome'] and reference['elapsed_s']==result['elapsed_s']
           and np.array_equal(reference['trace'],result['trace']))
    if not exact:raise RuntimeError('Captured simulation differs from the previously reported episode')
    arrays={key:np.asarray([frame[key] for frame in frames]) for key in frames[0]}
    np.savez_compressed(directory/'simulation.npz',**arrays)
    (directory/'rollout.json').write_text(json.dumps(result,indent=2)+'\n')
    manifest=dict(created_at=datetime.now().astimezone().isoformat(),seed=seed,
        controller='Map/state/response-aware fast expert; not a learned Model11',
        simulator='Frozen independent uncorrected-Model8 ERPM-speed effective-response plant',
        plant_file=str(plant_file.relative_to(REPO)),plant_sha256=sha(plant_file),
        frozen_teacher_sha256=sha(frozen_file),reference_rollout_sha256=sha(reference_file),
        exact_reference_trace_reproduced=exact,outcome=result['outcome'],
        completed_laps=result['progress_laps'],elapsed_s=result['elapsed_s'],
        mean_lap_s=result['elapsed_s']/5,mean_speed_mps=result['mean_speed_mps'],
        max_speed_mps=result['max_speed_mps'],physics_hz=40.,playback_speed=1.,
        teacher=frozen['teacher'],physical_vehicle_validated=False,
        source_sha256={name:sha(ROOT/name) for name in
            ['render_real_like_expert.py','utils/response_rollouts.py','utils/response_learning.py']})
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('[Capture]',json.dumps({k:manifest[k] for k in
        ['outcome','elapsed_s','mean_lap_s','max_speed_mps','exact_reference_trace_reproduced']}),flush=True)
    return arrays,manifest


def rectangle(x,y,yaw,length=.57,width=.29):
    points=np.array([[length/2,width/2],[length/2,-width/2],[-length/2,-width/2],[-length/2,width/2]])
    c,s=np.cos(yaw),np.sin(yaw)
    return points@np.array([[c,s],[-s,c]])+np.array([x,y])


def render(directory,data,manifest):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,
        'text.color':'#e5edf7','axes.labelcolor':'#c0ccdc','xtick.color':'#a5b7cd',
        'ytick.color':'#a5b7cd','axes.edgecolor':'#43516a','axes.facecolor':'#131e30',
        'figure.facecolor':'#0b1424','grid.color':'#35435a'})
    times=data['time_s'];states=data['state'];commands=data['command']
    tmax=float(times[-1]);fps=20
    map_dir=ROOT/'installation/maps/Qualifying_20261201'
    spec=YAML(typ='safe').load((map_dir/'Qualifying_20261201_map.yaml').read_text())
    image=np.asarray(Image.open(map_dir/spec['image']).convert('L'))[::-1].copy()
    ox,oy=spec['origin'][:2];resolution=spec['resolution']
    extent=[ox,ox+image.shape[1]*resolution,oy,oy+image.shape[0]*resolution]
    route=np.load(ROOT/manifest['teacher']['raceline_directory']/'Qualifying_20261201.npz')['points']
    fig=plt.figure(figsize=(16,9),dpi=100)
    fig.text(.04,.953,'FAST EXPERT  /  REAL-LIKE SIMULATION',fontsize=22,weight='bold')
    fig.text(.04,.916,'Frozen ERPM response  |  Qualifying map  |  40 Hz physics  |  1x playback',color='#91a8c5',fontsize=12)
    hud=fig.text(.735,.93,'',fontsize=15,color='#59d8da',animated=True)
    status=fig.text(.04,.865,'',fontsize=13,animated=True)
    full=fig.add_axes([.04,.415,.66,.43]);full.set_aspect('equal')
    full.imshow(image,origin='lower',extent=extent,cmap='gray',vmin=0,vmax=255)
    closed=np.vstack([route,route[0]])
    full.plot(closed[:,0],closed[:,1],color='#22abb8',lw=1.2,label='Optimized reference',alpha=.8)
    trail,=full.plot([],[],color='#ed9d2c',lw=1.3,animated=True)
    body=Polygon(np.zeros((4,2)),facecolor='#ef6b42',edgecolor='#5e180e',lw=1,animated=True,zorder=6)
    full.add_patch(body)
    nose,=full.plot([],[],color='#ef6b42',lw=2,animated=True,zorder=7)
    full.set_xlim(extent[:2]);full.set_ylim(extent[2:]);full.set_xlabel('Map x (m)');full.set_ylabel('Map y (m)')
    full.legend(loc='upper right',fontsize=9,facecolor='#131e30',labelcolor='#e5edf7')
    zoom=fig.add_axes([.735,.43,.23,.41]);zoom.set_aspect('equal')
    local=zoom.imshow(np.zeros((240,240)),origin='lower',extent=[-3,3,-3,3],
        cmap='gray',vmin=0,vmax=255,animated=True)
    local_route,=zoom.plot([],[],color='#22abb8',lw=1.2,animated=True)
    rays=LineCollection([],colors='#409caf',linewidths=.5,alpha=.55,animated=True);zoom.add_collection(rays)
    local_body=Polygon(np.zeros((4,2)),facecolor='#ef6b42',edgecolor='#5e180e',animated=True,zorder=6);zoom.add_patch(local_body)
    local_nose,=zoom.plot([],[],color='#ef6b42',lw=2,animated=True,zorder=7)
    zoom.set_xlim(-3,3);zoom.set_ylim(-3,3);zoom.set_title('LiDAR / car-centred view',fontsize=12,pad=10)
    zoom.set_xlabel('Relative x (m), north up');zoom.set_ylabel('Relative y (m)')
    speed=fig.add_axes([.055,.115,.415,.20]);steer=fig.add_axes([.54,.115,.415,.20])
    for ax in (speed,steer):
        ax.set_xlim(-12,0);ax.set_xticks([-12,-9,-6,-3,0]);ax.grid(alpha=.5);ax.set_xlabel('Seconds before current frame')
    speed.set_ylim(0,8.4);speed.set_ylabel('Speed (m/s)');speed.set_title('Target speed and simulated response',loc='left',fontsize=12)
    steer.set_ylim(-.53,.53);steer.set_ylabel('Steering (rad)');steer.set_title('Steering command and effective response',loc='left',fontsize=12)
    target_v,=speed.plot([],[],color='#eeb750',lw=1.6,label='Command',animated=True)
    actual_v,=speed.plot([],[],color='#59d8da',lw=1.8,label='Vehicle',animated=True)
    target_s,=steer.plot([],[],color='#eeb750',lw=1.6,label='Command',animated=True)
    actual_s,=steer.plot([],[],color='#59d8da',lw=1.8,label='Effective steering',animated=True)
    for ax in (speed,steer):ax.legend(loc='upper left',ncol=2,fontsize=9,facecolor='#131e30',labelcolor='#e5edf7')
    fig.text(.04,.032,'Map-aware expert demonstration  |  Response fitted from real logs  |  Not a real-car recording or a learned Model11',
             fontsize=10,color='#91a8c5')
    artists=[local,local_route,rays,trail,body,nose,local_body,local_nose,target_v,actual_v,target_s,actual_s,hud,status]
    fig.canvas.draw();background=fig.canvas.copy_from_bbox(fig.bbox)
    gx,gy=np.meshgrid(np.linspace(-3,3,240),np.linspace(-3,3,240))
    beam_ids=np.arange(0,data['scan'].shape[1],12)
    angles=np.linspace(-float(data['lidar_fov_rad'][0])/2,float(data['lidar_fov_rad'][0])/2,data['scan'].shape[1])[beam_ids]
    video=directory/'fast_expert_real_like_5laps.mp4'
    writer=imageio_ffmpeg.write_frames(str(video),(1600,900),fps=fps,codec='libx264',
        pix_fmt_out='yuv420p',macro_block_size=2,quality=None,ffmpeg_log_level='error',
        output_params=['-crf','20','-preset','fast','-movflags','+faststart','-threads','2'])
    writer.send(None)
    frame_ids=np.arange(1,len(times),2)
    if frame_ids[-1]!=len(times)-1:frame_ids=np.r_[frame_ids,len(times)-1]
    poster_id=int(frame_ids[np.argmin(abs(times[frame_ids]-min(20.,tmax*.3)))])
    try:
        for index,i in enumerate(frame_ids):
            t=times[i];x,y,delta,v,yaw=states[i,:5]
            fig.canvas.restore_region(background)
            local.set_data(cv2.remap(image,((x+gx-ox)/resolution-.5).astype(np.float32),
                ((y+gy-oy)/resolution-.5).astype(np.float32),cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=0))
            local_route.set_data(closed[:,0]-x,closed[:,1]-y)
            sensor=data['lidar_position'][i]-states[i,:2]
            ray_angles=yaw+angles;dist=data['scan'][i,beam_ids]
            ends=sensor+np.c_[np.cos(ray_angles)*dist,np.sin(ray_angles)*dist]
            rays.set_segments(np.stack([np.tile(sensor,(len(ends),1)),ends],axis=1))
            body.set_xy(rectangle(x,y,yaw));local_body.set_xy(rectangle(0.,0.,yaw))
            nose.set_data([x,x+.65*np.cos(yaw)],[y,y+.65*np.sin(yaw)])
            local_nose.set_data([0.,.65*np.cos(yaw)],[0.,.65*np.sin(yaw)])
            trail.set_data(states[:i+1,0],states[:i+1,1])
            begin=np.searchsorted(times,t-12);window=slice(begin,i+1);relative=times[window]-t
            target_v.set_data(relative,commands[window,1]);actual_v.set_data(relative,states[window,3])
            target_s.set_data(relative,commands[window,0]);actual_s.set_data(relative,states[window,2])
            completed=min(5,int(data['progress_laps'][i]))
            hud.set_text(f'{t:5.1f} s     Laps {completed}/5\n{v:4.2f} m/s     target {commands[i,1]:4.2f}')
            status.set_text('5 LAPS COMPLETED - NO COLLISION' if i==len(times)-1 else
                f'Lap {min(5,completed+1)} / 5     |     steering {commands[i,0]:+.3f} rad     |     collision: none')
            for artist in artists:
                (artist.axes.draw_artist(artist) if artist.axes else fig.draw_artist(artist))
            rgb=np.asarray(fig.canvas.buffer_rgba())[:,:,:3].copy()
            writer.send(rgb)
            if i==poster_id:Image.fromarray(rgb).save(directory/'preview.png')
            if index%200==0:print(f'[Video] {index+1}/{len(frame_ids)} frames',flush=True)
    finally:
        writer.close();plt.close(fig)
    cap=cv2.VideoCapture(str(video));count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));video_fps=cap.get(cv2.CAP_PROP_FPS)
    ok,first=cap.read();cap.release()
    if not ok or first.shape[:2]!=(900,1600) or count!=len(frame_ids) or abs(count/video_fps-tmax)>.06:
        raise RuntimeError('Encoded video timing or image validation failed')
    # One continuous flying lap for the inline animated preview, also at1x.
    first_lap=times[np.flatnonzero(data['progress_laps']>=1.)[0]]
    second_lap=times[np.flatnonzero(data['progress_laps']>=2.)[0]]
    gif=directory/'one_lap_preview.gif'
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y',
        '-ss',str(first_lap),'-t',str(second_lap-first_lap),'-i',str(video),
        '-filter_complex','fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle',
        '-loop','0',str(gif)],check=True)
    manifest.update(video=str(video.relative_to(REPO)),video_sha256=sha(video),video_fps=video_fps,
        video_frames=count,video_duration_s=count/video_fps,preview_seconds=[float(first_lap),float(second_lap)],
        gif=str(gif.relative_to(REPO)),poster=str((directory/'preview.png').relative_to(REPO)))
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('[Done]',str(video),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=int,default=26000)
    parser.add_argument('--output',type=Path,default=ROOT/'video/real_like_fast_expert_20261204')
    cli=parser.parse_args();directory=cli.output.resolve();directory.mkdir(parents=True,exist_ok=False)
    data,manifest=capture(directory,cli.seed)
    render(directory,data,manifest)


if __name__=='__main__':main()
