"""Side-by-side (ghost race) video of several policies on the same map.

  .venv\\Scripts\\python.exe -m racing.compare_video --out runs\\compare

Part 1: clean localization, no randomization, 2 laps from the start line.
Part 2 (--stale): a stale map, the estimate slides off at the same 3 places every lap (12/07 bags).
Then one part per --lost: each car gets the same localization faults at the same places on the track
        (a wrong match that puts the estimate metres away, dead-reckoning drifts in hairpins),
        on top of the measured jitter (racing/locnoise.py). A hollow ring shows where the car thinks it is.
--search tries fault placements and prints, per placement, which policies crash (to pick a case).
--wrong_start S DUR: one part each, the cars start at rest at S m along the line and the localizer starts on the
        look-alike straight (QUAL1201 is point-symmetric for s 14-23 / 45-54, env.MIRROR) for DUR s, then jumps back
        (the wrong-lock check, tools/mapping/README.md). --search_ws tries starts and durations.
"""
import argparse, copy, json, os, sys
import numpy as np
from multiprocessing import get_context

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# entity -> (policy, label, BGR colour); colours follow the categorical order, fixed per policy
POLICIES = {
    'expert': ('expert', 'teacher (Stanley, true pose)', (150, 150, 150)),
    'bc_old': ('runs/bc_QUAL1201/policy.npz', 'BC, old', (0, 166, 242)),            # yellow #f2a600
    'bc_new': ('runs/bc_QUAL1201_loc/policy.npz', 'BC, loc v1', (224, 125, 37)),  # blue #257de0
    'res_old': ('runs/bc_QUAL1201/residual/policy.npz', 'BC + residual, old', (48, 114, 244)),  # orange #f47230
    'res_new': ('runs/bc_QUAL1201_loc/residual/policy.npz', 'BC + residual, loc v1', (148, 184, 0)),  # aqua #00b894
    'bc_v2': ('runs/bc_QUAL1201_loc2/policy.npz', 'BC, loc v2 (12/08 eve)', (172, 127, 238)),        # magenta #ee7fac
    'res_v2': ('runs/bc_QUAL1201_loc2/residual/policy.npz', 'BC + residual, loc v2', (23, 138, 0)),   # green #008a17
    'res_v3': ('runs/bc_QUAL1201_v3/residual/policy.npz', 'BC + residual v3 (12/09)', (220, 60, 120)),  # violet #783cdc
    # optional 4th item: the policy's own racing line (default <map>_raceline.csv)
    'res_v4': ('runs/bc_QUAL1201_v4/residual/policy.npz', 'v4 (Stanley teacher)', (219, 91, 59),  # indigo #3b5bdb
               'installation/maps/QUAL1201/QUAL1201_raceline_acc5.csv'),
    'res_v6': ('runs/bc_QUAL1201_v6/residual/policy.npz', 'v6 (MPC teacher)', (108, 51, 214)),  # raspberry #d6336c
    'mpc': ('mpc', 'teacher (MPC, true pose)', (120, 120, 120)),
    'res_v8g': ('runs/bc_QUAL1201_v8/cand_it1300_g05/policy.npz', 'v8 it1300 x0.5 (12/10)', (23, 138, 0),  # green #008a17
                'installation/maps/QUAL1201/QUAL1201_raceline_alat9b.csv'),
    'bc_v10': ('runs/bc_QUAL1201_v10/policy.npz', 'v10 BC (12/10)', (224, 125, 37),  # blue #257de0
               'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'),
    'res_v10b': ('runs/bc_QUAL1201_v10/residual_priv_b/ckpt/it2343/policy.npz', 'v10b PPO it2343 (12/10)', (48, 114, 244),  # orange #f47230
                 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'),
}
# --steer_table: the simulator's steering limits for every car (configs/task/steer_<name>.yaml); spawned workers read it here
STEER_TABLE = os.environ.get('CV_STEER_TABLE') or None


def run(job):
    """job: (policy key, steps, faults or None, seed). faults: list of dicts
    {s: track position (m, from the start line, any lap), mode: 'lost'|'drift', dur, off: [along, lat, yaw], rate: [..]}"""
    key, steps, faults, seed = job[:4]
    start = job[4] if len(job) > 4 else 0.0  # start position (m along the line); faults stay at the same track places
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    from racing.env import RaceEnv, NO_RAND
    from racing.numpy_policy import NumpyPolicy
    line = os.path.join(ROOT, POLICIES[key][3]) if len(POLICIES[key]) > 3 else None
    env = RaceEnv(seed=seed, max_steps=steps, rand=NO_RAND, sim_rand=False, random_start=False, raceline=line,
                  expert='mpc' if key == 'mpc' else 'stanley', steer_table=STEER_TABLE)
    pol = None if key in ('expert', 'mpc') else NumpyPolicy(os.path.join(ROOT, POLICIES[key][0]))
    ws = [f for f in faults or [] if f.get('wrong_start')]
    faults = [f for f in faults or [] if not f.get('wrong_start')] if ws else faults
    if ws:
        o = env.reset(start_index=int(round(ws[0]['s'] / env.line.ds)) % env.line.n)
    else:
        o = env.reset(start_index=int(round(start / env.line.ds)) % env.line.n)
        if start and faults:  # fault s = track position (+ L per lap) -> progress from this start
            Ln = env.line.length
            faults = [dict(f, s=(f['s'] - start) % Ln + Ln * np.floor(f['s'] / Ln)) if 's' in f and not f.get('zone') else f
                      for f in faults]
    zones = [f for f in faults or [] if f.get('zone')]
    if faults is not None:
        env.loc.reset(1.0, 'stale' if zones else 'good')
        env.loc.GLITCH_RATE = 0.0; env.loc.LOST_RATE = {'good': 0.0, 'stale': 0.0}  # only the scripted faults, same for every car
        env.loc.zones = [dict(s0=z['s'], len=z['len'], off=np.array(z['off'], float), tail=z['tail'], q=z['q']) for z in zones]
    if ws:  # the localizer starts on the look-alike straight (exact point mirror, map-frame error), then jumps back
        if faults is None:
            env.loc.reset(1.0, 'good'); env.loc.GLITCH_RATE = 0.0; env.loc.LOST_RATE = {'good': 0.0, 'stale': 0.0}
        env._force_wrong(ws[0]['dur'], ws[0].get('q', 0.25), mirror=True)
        o = env._obs()
    todo = sorted([f for f in faults or [] if not f.get('zone')], key=lambda f: f['s'])
    R, done, trunc = [], False, False
    while not (done or trunc):
        while todo and env.progress >= todo[0]['s']:
            f = todo.pop(0)
            env.loc.force(f['mode'], f['dur'], f['off'], f.get('q', 0.75))
        a = env.expert_action() if pol is None else pol(o)
        o, r, done, trunc, info = env.step(a)
        ex, ey, eyaw = env.est
        R.append([env.t * env.args.timestep, env.x, env.y, env.yaw, env.speed, env.progress, ex, ey, eyaw,
                  env.quality, {'track': 0, 'glitch': 1, 'stale': 1, 'lost': 2}[env.loc.mode]])
    return key, np.array(R), bool(done), [round(x, 2) for x in env.laps]


def run_car(job):
    """the car pipeline (CarDriver: real localizer on the scans, policy, speed conversion) drives the sim car, as in
    racing/car_sim_test.py. job: (key, steps, start s, sim map, localizer hits prefix or '' for the 12/01 SLAM hits,
    res_q_off or None). Same record columns as run(); column 10: 0 = estimate within 0.3 m, 1 = off, 2 = > 1 m off."""
    key, steps, start, sim_map, hits, q_off = job
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    import racing.env as E
    from racing.car_driver import CarDriver
    if sim_map in E.MIRROR or sim_map == 'QUAL1201':
        pass
    else:
        E.MIRROR[sim_map] = E.MIRROR['QUAL1201']; E.MIRROR_DS[sim_map] = E.MIRROR_DS['QUAL1201']
    line = os.path.join(ROOT, POLICIES[key][3]) if len(POLICIES[key]) > 3 else None
    env = E.RaceEnv(map_name=sim_map, seed=1, max_steps=steps, raceline=line, rand=E.NO_RAND, sim_rand=False,
                    random_start=False, steer_table=STEER_TABLE)
    L = env.line
    i0 = int(round(start / L.ds)) % L.n
    env.reset(start_index=i0)
    drv = CarDriver(os.path.join(ROOT, 'installation', 'maps', 'QUAL1201'), os.path.join(ROOT, POLICIES[key][0]),
                    hits=os.path.join(ROOT, hits) if hits else None, start_pose=(L.x[i0], L.y[i0], L.psi[i0]),
                    raceline_path=line, v_limit=8.0, lidar_x=0.155, tinc=0.0, res_q_off=q_off)
    drv.set_enabled(True)
    fov = 4.7; amin, ainc = -fov / 2, fov / (len(env.scan) - 1); dt = env.args.timestep
    R, done = [], False
    for k in range(steps):
        drv.on_core(k * dt, env.speed * drv.erpm_per_mps)
        steer, cmd = drv.on_scan(k * dt, env.scan, amin, ainc); drv.on_steer(k * dt, steer)
        d = drv.last
        err = np.hypot(d['x'] - env.x, d['y'] - env.y)
        R.append([env.t * dt, env.x, env.y, env.yaw, env.speed, env.progress, d['x'], d['y'], d['yaw'], d['quality'],
                  0 if err < 0.3 else (1 if err < 1.0 else 2)])
        _, _, done, trunc, info = env.step(env.to_action(steer, cmd * drv.cmd_erpm_gain / drv.erpm_per_mps))
        if done or trunc:
            break
    return key, np.array(R), bool(done), [round(x, 2) for x in env.laps]


def put(img, txt, xy, color=(25, 25, 25), scale=0.6, th=1):
    import cv2
    cv2.putText(img, txt, xy, cv2.FONT_HERSHEY_SIMPLEX, scale, color, th, cv2.LINE_AA)


def render(md, line, runs, keys, title, note, frames, dt):
    import cv2
    n = max(len(runs[k][0]) for k in keys)
    for k in list(range(0, n, 2)) + [n - 1] * 30:  # 20 fps = real time, hold the last frame 1.5 s
        f = md.base.copy()
        md.poly(f, line.x, line.y, (210, 210, 210), 2, closed=True)
        put(f, title, (16, 30), scale=0.7, th=2)
        put(f, note, (16, 56), (90, 90, 90), 0.5)
        put(f, f't {min(k, n - 1) * dt:5.2f} s', (f.shape[1] - 130, 30), scale=0.6)
        for row, key in enumerate(keys):
            R, crash, laps = runs[key]
            col = POLICIES[key][2]
            j = min(k, len(R) - 1)
            j0 = max(0, j - 40)
            md.poly(f, R[j0:j + 1, 1], R[j0:j + 1, 2], col, 3)
            c = md.px(R[j, 1], R[j, 2])
            h = md.px(R[j, 1] + 0.35 * np.cos(R[j, 3]), R[j, 2] + 0.35 * np.sin(R[j, 3]))
            if R[j, 10] > 0 or np.hypot(R[j, 6] - R[j, 1], R[j, 7] - R[j, 2]) > 0.3:  # estimate far off: show it
                e = md.px(R[j, 6], R[j, 7])
                cv2.line(f, tuple(c), tuple(e), col, 1, cv2.LINE_AA)
                cv2.circle(f, tuple(e), 11, col, 2, cv2.LINE_AA)
            cv2.circle(f, tuple(c), 8, col, -1, cv2.LINE_AA)
            cv2.line(f, tuple(c), tuple(h), (25, 25, 25), 2, cv2.LINE_AA)
            done_lap = [l for l in laps]
            t_now = R[j, 0]
            lap_txt = '  '.join(f'lap{i + 1} {l:.2f}s' for i, l in enumerate(done_lap) if sum(done_lap[:i + 1]) <= t_now + 1e-6)
            if crash and k >= len(R) - 1:
                status = 'CRASH'
                cv2.drawMarker(f, tuple(c), (60, 60, 220), cv2.MARKER_TILTED_CROSS, 26, 3)
            else:
                status = f'{R[j, 4]:.1f} m/s'
            loc = ['', '  loc error: shifted', '  loc error: WRONG PLACE'][int(R[j, 10])]  # glitch/stale map | wrong lock
            y = 86 + 26 * row
            cv2.line(f, (16, y - 5), (46, y - 5), col, 4, cv2.LINE_AA)
            put(f, f'{POLICIES[key][1]}', (54, y))
            put(f, f'{status}{loc}', (330, y), (60, 60, 220) if status == 'CRASH' or loc else (25, 25, 25))
            put(f, lap_txt, (720, y), (90, 90, 90), 0.5)
        frames.append(f[:f.shape[0] // 2 * 2, :f.shape[1] // 2 * 2, ::-1])


# stale map like the 12/07 bags with the 12/01 map: the estimate slides off at the same places every lap
STALE_1207 = [dict(zone=True, s=25.9, len=1.5, off=[0.7, 0.45, 0.05], tail=0.3, q=0.3),
              dict(zone=True, s=37.7, len=4.3, off=[1.3, 0.35, 0.08], tail=0.4, q=0.5),
              dict(zone=True, s=44.5, len=12.0, off=[2.8, 2.8, 0.6], tail=0.8, q=0.33)]

FAULTS = [  # same places for every car (track position s in m from the start line; lap 2 = s + L)
    dict(s=33.0, mode='glitch', dur=0.4, off=[0.45, 0.1, 0.05], q=0.5),
    dict(s=2.0, mode='glitch', dur=0.3, off=[-0.4, 0.05, -0.05], q=0.5),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'runs', 'compare'))
    ap.add_argument('--steps', type=int, default=1400)
    ap.add_argument('--lost', type=float, nargs=5, action='append', default=[], metavar=('S', 'ALONG', 'LAT', 'YAW', 'DUR'),
                    help='wrong-match fault, one video part each: track position in lap 2 (m from the start line), '
                         'offset along/lat (m), yaw (rad), duration (s)')
    ap.add_argument('--search', action='store_true')
    ap.add_argument('--stale', action='store_true', help='add a part with a stale map like 12/07 (STALE_1207)')
    ap.add_argument('--clean_keys', nargs='+', default=['expert', 'bc_new', 'res_old', 'res_new'])
    ap.add_argument('--fault_keys', nargs='+', default=['bc_old', 'bc_new', 'res_old', 'res_new'])
    ap.add_argument('--keys', nargs='+', default=['bc_old', 'bc_new', 'res_old', 'res_new'], help='policies for --search')
    ap.add_argument('--wrong_start', type=float, nargs=2, action='append', default=[], metavar=('S', 'DUR'),
                    help='wrong-start part: start at S m along the line, estimate on the look-alike straight for DUR s')
    ap.add_argument('--search_ws', action='store_true', help='try wrong starts on both straights, print who crashes')
    ap.add_argument('--start', type=float, default=0.0,
                    help='start position of parts 1-3 (m along the racing line; QUAL1201: 0 = top-left hairpin, 42 = top straight)')
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--steer_table', default=None, help='simulator steering table for every car, e.g. v10 (configs/task/steer_v10.yaml)')
    ap.add_argument('--car', nargs=4, action='append', default=[], metavar=('SIM_MAP', 'HITS', 'RES_Q_OFF', 'TITLE'),
                    help="real-localizer part (CarDriver, from --start, 2 laps): sim walls SIM_MAP, localizer walls HITS "
                         "(SLAM prefix; '' = 12/01 SLAM hits), RES_Q_OFF (residual off below this quality; -1 = never)")
    a = ap.parse_args()
    if a.steer_table:
        os.environ['CV_STEER_TABLE'] = a.steer_table
        global STEER_TABLE
        STEER_TABLE = a.steer_table
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    from racing.env import RaceEnv, NO_RAND
    from racing.review import MapDraw
    L = RaceEnv(rand=NO_RAND, sim_rand=False).line
    pool = get_context('spawn').Pool(a.workers)

    if a.search:  # which wrong-match placements separate the policies (lap 2: everybody is up to speed)
        keys = a.keys
        cases = [(s, al) for s in np.arange(0, L.length, 2.5) for al in (-2.0, 2.0)]
        jobs = [(k, a.steps, FAULTS + [dict(s=L.length + s, mode='lost', dur=1.2, off=[al, 0.15, 0.3], q=0.75)], 1) for s, al in cases for k in keys]
        res = pool.map(run, jobs)
        for i, (s, al) in enumerate(cases):
            crash = {k: c for k, _, c, _ in res[len(keys) * i:len(keys) * (i + 1)]}
            print(f's {s:5.1f} along {al:+.0f}: ' + ' '.join(f"{k}:{'X' if crash[k] else '.'}" for k in keys), flush=True)
        return

    if a.search_ws:
        keys = a.keys
        cases = [(s, d) for s in list(np.arange(14, 23.5, 1.0)) + list(np.arange(45, 54.5, 1.0)) for d in (2.0, 4.0, 6.0)]
        res = pool.map(run, [(k, 400, [dict(wrong_start=True, s=s, dur=d)], 1) for s, d in cases for k in keys])
        for i, (s, d) in enumerate(cases):
            r = res[len(keys) * i:len(keys) * (i + 1)]
            print(f's {s:4.1f} dur {d:.0f}: ' + ' '.join(f"{k}:{'X' if c else '.'}" for k, _, c, _ in r), flush=True)
        return

    os.makedirs(a.out, exist_ok=True)
    md = MapDraw('QUAL1201', head=185)
    frames, summary = [], {}
    dt = 0.025
    # part 1: clean localization
    keys1 = a.clean_keys
    r1 = {k: (R, c, l) for k, R, c, l in pool.map(run, [(k, a.steps, None, 1, a.start) for k in keys1])}
    render(md, L, r1, keys1, '1) clean localization, no randomization', f'same start ({a.start:.0f} m), 2 laps', frames, dt)
    summary['clean'] = {k: {'crash': r1[k][1], 'laps': r1[k][2]} for k in keys1}
    keys2 = a.fault_keys
    part = 2
    if a.stale:
        r2 = {k: (R, c, l) for k, R, c, l in pool.map(run, [(k, a.steps, STALE_1207, 1, a.start) for k in keys2])}
        render(md, L, r2, keys2, f'{part}) stale map: part of the course changed since mapping',
               'ring = where the car thinks it is. Like 12/07 with the 12/01 map: same 3 places every lap, 0.7 m, 1.3 m, 3 m + 0.6 rad; quality 0.3-0.5',
               frames, dt)
        summary['stale'] = {k: {'crash': r2[k][1], 'laps': r2[k][2], 'progress': round(float(r2[k][0][-1, 5]), 1)} for k in keys2}
        part += 1
    # then: localization faults at fixed places, one wrong match per part (in lap 2)
    for n, (s, al, la, yw, dur) in enumerate(a.lost):
        faults = FAULTS + [dict(s=L.length + s, mode='lost', dur=dur, off=[al, la, yw], q=0.75)]
        r2 = {k: (R, c, l) for k, R, c, l in pool.map(run, [(k, a.steps, faults, 1, a.start) for k in keys2])}
        render(md, L, r2, keys2, f'{part + n}) wrong match, same place for every car',
               f'ring = where the car thinks it is. Glitches in 2 hairpins; lap 2 at {s:.1f} m: wrong match {al:+.0f} m along, '
               f'{yw:.1f} rad for {dur:.1f} s, quality looks fine', frames, dt)
        summary[f'faults_{n + 1}'] = {k: {'crash': r2[k][1], 'laps': r2[k][2], 'progress': round(float(r2[k][0][-1, 5]), 1)}
                                      for k in keys2}
        summary[f'faults_{n + 1}']['fault_list'] = faults
    for n, (s, dur) in enumerate(a.wrong_start):
        f = [dict(wrong_start=True, s=s, dur=dur)]
        r3 = {k: (R, c, l) for k, R, c, l in pool.map(run, [(k, a.steps, f, 1) for k in keys2])}
        render(md, L, r3, keys2, f'{part + len(a.lost) + n}) wrong start: localizer on the look-alike straight',
               f'start at rest at {s:.0f} m; the estimate (ring) is on the mirrored straight (up to {dur:.0f} s; past the '
               f'look-alike part it dead-reckons <= 1 s), quality 0.25, then jumps back', frames, dt)
        summary[f'wrong_start_{n + 1}'] = {k: {'crash': r3[k][1], 'laps': r3[k][2], 'progress': round(float(r3[k][0][-1, 5]), 1)}
                                           for k in keys2}
    for n, (sim_map, hits, q_off, title) in enumerate(a.car):
        q = float(q_off)
        r4 = {k: (R, c, l) for k, R, c, l in pool.map(run_car, [(k, a.steps, a.start, sim_map, hits, q if q >= 0 else None) for k in keys2])}
        md_c = copy.copy(md)  # same crop and size as the other parts; walls of sim_map, dark red = walls not in the 12/01 map
        import cv2
        d = os.path.join(ROOT, 'installation', 'maps')
        new = cv2.imread(os.path.join(d, sim_map, f'{sim_map}_map.png'), cv2.IMREAD_GRAYSCALE)
        old = cv2.imread(os.path.join(d, 'QUAL1201', 'QUAL1201_map.png'), cv2.IMREAD_GRAYSCALE)
        hh, ww = md.base.shape[0] - md.head, md.base.shape[1]
        cut = lambda m: cv2.resize(m[md.r0:md.r0 + hh // md.S, md.c0:md.c0 + ww // md.S].astype(np.uint8), (ww, hh),
                                   interpolation=cv2.INTER_NEAREST) > 0
        md_c.base = md.base.copy(); body = md_c.base[md.head:]
        body[cut(new < 128)] = (70, 70, 70); body[cut(new >= 250)] = (255, 255, 255)
        body[cut((new < 128) & (old >= 128))] = (40, 40, 170)
        render(md_c, L, r4, keys2, f'{part + len(a.lost) + len(a.wrong_start) + n}) {title}',
               f'car pipeline, real localizer on {os.path.basename(hits) if hits else "QUAL1201 (12/01)"} SLAM walls; '
               f'dark red = walls added since 12/01; residual off if quality < {q_off}; ring = estimate', frames, dt)
        summary[f'car_{n + 1}'] = {k: {'crash': r4[k][1], 'laps': r4[k][2], 'progress': round(float(r4[k][0][-1, 5]), 1)}
                                   for k in keys2}
    pool.close()
    try:
        from moviepy import ImageSequenceClip
    except ImportError:
        from moviepy.editor import ImageSequenceClip
    ImageSequenceClip(frames, fps=20).write_videofile(os.path.join(a.out, 'compare.mp4'), codec='libx264', audio=False,
                                                      logger=None, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    import cv2
    cv2.imwrite(os.path.join(a.out, 'last_frame.png'), frames[-1][:, :, ::-1])
    json.dump(summary, open(os.path.join(a.out, 'summary.json'), 'w'), indent=1)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
