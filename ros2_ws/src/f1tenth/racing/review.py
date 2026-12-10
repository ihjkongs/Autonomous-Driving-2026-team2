"""Review page for a BC / BC + residual pair: paths on the map, lap-2 profiles, a delay case, a video.

  .venv\\Scripts\\python.exe -m racing.review runs\\bc_QUAL1201

Writes <run>/review/: review.html (open in a browser), paths.png, delay_case.png, race.mp4.
Uses only numpy / cv2 / moviepy (no matplotlib); the charts are inline SVG drawn by the page.
"""
import argparse, json, os, sys
import numpy as np
import cv2
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from racing.env import RaceEnv, NO_RAND
from racing.numpy_policy import NumpyPolicy

BLUE, ORANGE, GRAY = (224, 125, 37), (48, 114, 244), (150, 150, 150)  # BGR of #257de0, #f47230, neutral


def record(pol, seed, rand, steps):
    kw = {} if rand else dict(rand=NO_RAND, sim_rand=False, random_start=False)
    env = RaceEnv(seed=seed, max_steps=steps, **kw)
    o = env.reset()
    R = []
    done = trunc = False
    while not (done or trunc):
        a_bc, a = pol.parts(o)
        o, r, done, trunc, info = env.step(a)
        R.append([env.t * env.args.timestep, env.x, env.y, env.yaw, env.speed, env.progress, env.i_true,
                  a_bc[0], a_bc[1], a[0], a[1], env.env.steer_limit(env.speed), info['turn_ratio'], info['lat_err'],
                  float(np.min(env.scan))])
    return env, np.array(R), bool(done)


class MapDraw:
    def __init__(self, map_name, scale=3, head=130):
        d = os.path.join(ROOT, 'installation', 'maps', map_name)
        m = yaml.safe_load(open(os.path.join(d, f'{map_name}_map.yaml')))
        img = cv2.imread(os.path.join(d, m['image']), cv2.IMREAD_GRAYSCALE)
        self.res, self.org, self.H, self.S = m['resolution'], m['origin'], img.shape[0], scale
        vis = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        vis[img == 255] = (255, 255, 255)
        vis[img < 128] = (70, 70, 70)
        ys, xs = np.nonzero(img == 255)  # crop to the drivable area, keep a white header for legends/text
        pad = 8
        self.c0, self.r0 = max(xs.min() - pad, 0), max(ys.min() - pad, 0)
        vis = vis[self.r0:ys.max() + pad + 1, self.c0:xs.max() + pad + 1]
        vis = cv2.resize(vis, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
        self.head = head
        self.base = np.vstack([np.full((self.head, vis.shape[1], 3), 255, np.uint8), vis])

    def px(self, x, y):
        return np.stack([((np.asarray(x) - self.org[0]) / self.res - self.c0) * self.S,
                         (self.H - 1 - (np.asarray(y) - self.org[1]) / self.res - self.r0) * self.S + self.head], -1).astype(np.int32)

    def poly(self, img, x, y, color, w=2, closed=False, dashed=False):
        p = self.px(x, y)
        if dashed:
            for k in range(0, len(p) - 1, 6):
                cv2.polylines(img, [p[k:k + 4].reshape(-1, 1, 2)], False, color, w, cv2.LINE_AA)
        else:
            cv2.polylines(img, [p.reshape(-1, 1, 2)], closed, color, w, cv2.LINE_AA)


def legend(img, items, y0=26):
    for k, (txt, col) in enumerate(items):
        y = y0 + 26 * k
        cv2.line(img, (16, y - 5), (46, y - 5), col, 3, cv2.LINE_AA)
        cv2.putText(img, txt, (54, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (25, 25, 25), 1, cv2.LINE_AA)


def lap2(R, L):
    m = (R[:, 5] > L) & (R[:, 5] <= 2 * L)
    return R[m]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run', help='BC run dir (contains policy.npz and residual/policy.npz)')
    ap.add_argument('--map', default='QUAL1201')
    ap.add_argument('--residual', default='residual')
    a = ap.parse_args()
    out = os.path.join(a.run, 'review'); os.makedirs(out, exist_ok=True)
    bc = NumpyPolicy(os.path.join(a.run, 'policy.npz'))
    rs = NumpyPolicy(os.path.join(a.run, a.residual, 'policy.npz'))
    md = MapDraw(a.map)

    # 1) no randomization, two laps from the start line
    env, Rb, cb = record(bc, 7, False, 1500)
    _, Rr, cr = record(rs, 7, False, 1500)
    line, L = env.line, env.line.length
    args = env.args
    lb, lr = lap2(Rb, L), lap2(Rr, L)
    img = md.base.copy()
    md.poly(img, line.x, line.y, GRAY, 2, dashed=True)
    md.poly(img, lb[:, 1], lb[:, 2], BLUE, 2)
    md.poly(img, lr[:, 1], lr[:, 2], ORANGE, 2)
    legend(img, [('OCP racing line', GRAY), ('BC', BLUE), ('BC + residual', ORANGE)])
    for i in range(0, line.n, 50):  # distance marks every 5 m
        p = md.px(line.x[i], line.y[i])
        cv2.putText(img, f'{line.s[i]:.0f}', tuple(p + [6, -6]), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (90, 90, 90), 1, cv2.LINE_AA)
    cv2.imwrite(os.path.join(out, 'paths.png'), img)

    # 2) a randomized episode with +50 ms delay where BC crashes
    case = None
    for seed in range(10_000, 10_200):
        e, R1, c1 = record(bc, seed, True, 1500)
        if e.delay == 2 and c1:
            e2, R2, c2 = record(rs, seed, True, 1500)
            case = dict(seed=seed, delay_ms=e.delay * 25, steer_scale=round(e.env.real_steer_scale, 3),
                        accel_scale=round(e.env.real_accel_scale, 3), bc_crash=c1, res_crash=c2,
                        bc_progress=round(float(R1[-1, 5]), 1), res_laps=[round(x, 2) for x in e2.laps])
            break
    img2 = md.base.copy()
    md.poly(img2, line.x, line.y, GRAY, 2, dashed=True)
    md.poly(img2, R2[:, 1], R2[:, 2], ORANGE, 2)
    md.poly(img2, R1[:, 1], R1[:, 2], BLUE, 2)
    p = md.px(R1[-1, 1], R1[-1, 2])
    cv2.drawMarker(img2, tuple(p), (40, 40, 220), cv2.MARKER_TILTED_CROSS, 22, 3)
    cv2.putText(img2, 'BC crash', tuple(p + [14, 6]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 40, 220), 2, cv2.LINE_AA)
    legend(img2, [('OCP racing line', GRAY), ('BC (crashes)', BLUE), ('BC + residual', ORANGE)])
    cv2.putText(img2, f"extra delay {case['delay_ms']} ms, steer x{case['steer_scale']}, accel x{case['accel_scale']}",
                (16, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (25, 25, 25), 1, cv2.LINE_AA)
    cv2.imwrite(os.path.join(out, 'delay_case.png'), img2)

    # 3) video: both cars together (ghost race), then the delay case
    frames = []
    def clip(Ra, Rb_, title, crash_a):
        n = max(len(Ra), len(Rb_))
        for k in range(0, n, 2):  # 20 fps = real time
            f = md.base.copy()
            md.poly(f, line.x, line.y, (205, 205, 205), 2, closed=True)
            for R, col in ((Ra, BLUE), (Rb_, ORANGE)):
                j = min(k, len(R) - 1)
                j0 = max(0, j - 40)
                md.poly(f, R[j0:j + 1, 1], R[j0:j + 1, 2], col, 3)
                c = md.px(R[j, 1], R[j, 2])
                h = md.px(R[j, 1] + 0.35 * np.cos(R[j, 3]), R[j, 2] + 0.35 * np.sin(R[j, 3]))
                cv2.circle(f, tuple(c), 8, col, -1, cv2.LINE_AA); cv2.line(f, tuple(c), tuple(h), (25, 25, 25), 2, cv2.LINE_AA)
            jb, jr = min(k, len(Ra) - 1), min(k, len(Rb_) - 1)
            cv2.putText(f, title, (16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (25, 25, 25), 2, cv2.LINE_AA)
            cv2.putText(f, f't {k * args.timestep:5.2f} s', (16, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (25, 25, 25), 1, cv2.LINE_AA)
            sb = 'CRASH' if crash_a and k >= len(Ra) - 1 else f'{Ra[jb, 4]:.1f} m/s'
            cv2.putText(f, f'BC {sb}', (16, 88), cv2.FONT_HERSHEY_SIMPLEX, 0.6, BLUE, 2, cv2.LINE_AA)
            cv2.putText(f, f'BC + residual {Rb_[jr, 4]:.1f} m/s', (16, 114), cv2.FONT_HERSHEY_SIMPLEX, 0.6, ORANGE, 2, cv2.LINE_AA)
            frames.append(f[:f.shape[0] // 2 * 2, :f.shape[1] // 2 * 2, ::-1])  # H.264 yuv420p needs even sizes
    clip(Rb, Rr, 'no randomization, 2 laps from the start line', cb)
    clip(R1, R2, f"randomized: extra delay {case['delay_ms']} ms", True)
    try:
        from moviepy import ImageSequenceClip  # moviepy 2
    except ImportError:
        from moviepy.editor import ImageSequenceClip
    ImageSequenceClip(frames, fps=20).write_videofile(os.path.join(out, 'race.mp4'), codec='libx264', audio=False,
                                                      logger=None, ffmpeg_params=['-pix_fmt', 'yuv420p'])

    # 4) data for the page
    def prof(R):
        s = R[:, 5] - L
        st_bc, st = R[:, 7] * args.max_steer, R[:, 9] * args.max_steer
        un = lambda u: (u + 1) / 2 * (args.max_speed - args.min_speed) + args.min_speed
        return {'s': s.round(2).tolist(), 'v': R[:, 4].round(2).tolist(), 'plan': line.v[R[:, 6].astype(int)].round(2).tolist(),
                'steer': st.round(3).tolist(), 'lim': R[:, 11].round(3).tolist(), 'dsteer': (st - st_bc).round(3).tolist(),
                'dv': (un(R[:, 10]) - un(R[:, 8])).round(2).tolist(), 'turn': R[:, 12].round(3).tolist(),
                'e': R[:, 13].round(3).tolist(), 'wall': R[:, 14].round(3).tolist()}
    ev = {}
    ef = os.path.join(a.run, 'eval.txt')
    if os.path.exists(ef):
        for ln in open(ef, encoding='utf-8'):
            k, js = ln.split(' ', 1)
            ev[os.path.basename(os.path.dirname(k)) if k.endswith('.npz') else k] = json.loads(js)
    data = {'bc': prof(lb), 'res': prof(lr),
            'laps': {'bc': lap_times(Rb, L, args.timestep), 'res': lap_times(Rr, L, args.timestep)},
            'case': case, 'eval': ev, 'line_length': round(L, 2)}
    html = open(os.path.join(os.path.dirname(__file__), 'review_template.html'), encoding='utf-8').read()
    open(os.path.join(out, 'review.html'), 'w', encoding='utf-8').write(html.replace('/*DATA*/null', json.dumps(data)))
    print('wrote', out, json.dumps({'laps': data['laps'], 'case': case}))


def lap_times(R, L, dt):
    t = []
    for k in (1, 2):
        idx = np.nonzero(R[:, 5] >= k * L)[0]
        if len(idx):
            t.append(round(float(R[idx[0], 0]) - (sum(t) if t else 0.0), 2))
    return t


if __name__ == '__main__':
    main()
