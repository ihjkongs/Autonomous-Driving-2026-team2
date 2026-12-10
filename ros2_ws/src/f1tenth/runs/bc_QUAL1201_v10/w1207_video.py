"""Video of w1207_crash.npz episodes: v10 BC and v10b it2343 from the same start on QUAL1201W1207c (sim walls 12/01 +
12/07 changes), the real localizer on the 12/01 map. Ring = where the car thinks it is (drawn when > 0.3 m off).
Map: dark red = walls added since 12/01 (the localizer does not know them), light green = 12/01 walls gone.
  .venv/Scripts/python.exe runs/bc_QUAL1201_v10/w1207_video.py 3 13 28     -> w1207_crash.mp4 (one part per episode)
"""
import os, sys, json
import numpy as np
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
R = os.path.join(ROOT, 'runs', 'bc_QUAL1201_v10')
from racing.review import MapDraw
from racing.obs import Raceline

CARS = [('BC', 'v10 BC', (224, 125, 37)), ('it2343', 'v10b PPO it2343', (48, 114, 244))]  # BGR: blue, orange
DT = 0.025


def put(img, txt, xy, color=(25, 25, 25), scale=0.6, th=1):
    cv2.putText(img, txt, xy, cv2.FONT_HERSHEY_SIMPLEX, scale, color, th, cv2.LINE_AA)


def base_map():
    md = MapDraw('QUAL1201W1207c', head=150)
    d = os.path.join(ROOT, 'installation', 'maps')
    new = cv2.imread(os.path.join(d, 'QUAL1201W1207c', 'QUAL1201W1207c_map.png'), cv2.IMREAD_GRAYSCALE)
    old = cv2.imread(os.path.join(d, 'QUAL1201', 'QUAL1201_map.png'), cv2.IMREAD_GRAYSCALE)
    h, w = md.base.shape[0] - md.head, md.base.shape[1]
    def crop(m):
        m = m[md.r0:md.r0 + h // md.S, md.c0:md.c0 + w // md.S].astype(np.uint8)
        return cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST) > 0
    added = crop((new < 128) & (old >= 128)); gone = crop((old < 128) & (new >= 128))
    body = md.base[md.head:]
    body[added] = (40, 40, 170); body[gone] = (150, 215, 150)
    return md


def render(md, line, recs, crash, title, frames):
    n = max(len(r) for r in recs.values())
    onset = min([int(np.argmax(r[:, 11] > 1.0)) for r in recs.values() if (r[:, 11] > 1.0).any()] or [0])
    k0 = max(0, onset - 160)
    k1 = min(n, max(len(recs['it2343']), onset + 200) + 80) if crash['it2343'] else min(n, onset + 280)
    for k in list(range(k0, k1, 2)) + [k1 - 1] * 30:
        f = md.base.copy()
        md.poly(f, line.x, line.y, (205, 205, 205), 2, closed=True)
        put(f, title, (16, 28), scale=0.65, th=2)
        put(f, 'ring = where the car thinks it is (real localizer, 12/01 map).  dark red = walls added on 12/07, green = 12/01 walls gone',
            (16, 52), (90, 90, 90), 0.45)
        put(f, f't {k * DT:5.1f} s', (f.shape[1] - 120, 28))
        for row, (key, label, col) in enumerate(CARS):
            r = recs[key]; j = min(k, len(r) - 1)
            md.poly(f, r[max(0, j - 40):j + 1, 1], r[max(0, j - 40):j + 1, 2], col, 3)
            c = md.px(r[j, 1], r[j, 2]); hd = md.px(r[j, 1] + 0.35 * np.cos(r[j, 3]), r[j, 2] + 0.35 * np.sin(r[j, 3]))
            err = r[j, 11]
            if err > 0.3:
                e = md.px(r[j, 6], r[j, 7])
                cv2.line(f, tuple(c), tuple(e), col, 1, cv2.LINE_AA); cv2.circle(f, tuple(e), 11, col, 2, cv2.LINE_AA)
            cv2.circle(f, tuple(c), 8, col, -1, cv2.LINE_AA); cv2.line(f, tuple(c), tuple(hd), (25, 25, 25), 2, cv2.LINE_AA)
            ended = crash[key] and k >= len(r) - 1
            if ended:
                cv2.drawMarker(f, tuple(c), (40, 40, 200), cv2.MARKER_TILTED_CROSS, 26, 3)
            y = 84 + 26 * row
            cv2.line(f, (16, y - 5), (46, y - 5), col, 4, cv2.LINE_AA)
            put(f, label, (54, y))
            put(f, 'CRASH' if ended else f'{r[j, 4]:.1f} m/s', (260, y), (40, 40, 200) if ended else (25, 25, 25))
            put(f, f'loc error {err:4.1f} m  quality {r[j, 9]:.2f}  steer {r[j, 10]:+.2f}', (370, y),
                (40, 40, 200) if err > 1.0 else (90, 90, 90), 0.5)
        frames.append(f[:f.shape[0] // 2 * 2, :f.shape[1] // 2 * 2, ::-1])


if __name__ == '__main__':
    eps = [int(x) for x in sys.argv[1:]] or [3, 13, 28]
    z = np.load(os.path.join(R, 'w1207_crash.npz')); meta = json.loads(str(z['meta']))
    line = Raceline(os.path.join(ROOT, 'installation/maps/QUAL1201/QUAL1201_raceline_v10.csv'))
    md = base_map(); frames = []
    for p, i in enumerate(eps):
        recs = {k: z[f'{k}_{i}'] for k, _, _ in CARS}
        crash = {k: meta[k][i]['crash'] for k, _, _ in CARS}
        res = ', '.join(f"{lab} {'crash' if crash[k] else 'ok'}" for k, lab, _ in CARS)
        render(md, line, recs, crash, f'{p + 1}) QUAL1201W1207c episode {i} (start s {meta["BC"][i]["s0"]:.1f} m): {res}', frames)
    try:
        from moviepy import ImageSequenceClip
    except ImportError:
        from moviepy.editor import ImageSequenceClip
    out = os.path.join(R, 'w1207_crash.mp4')
    ImageSequenceClip(frames, fps=20).write_videofile(out, codec='libx264', audio=False, logger=None, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    cv2.imwrite(os.path.join(R, 'w1207_crash_frame.png'), frames[len(frames) // 3][:, :, ::-1])
    print(out, len(frames), 'frames')
