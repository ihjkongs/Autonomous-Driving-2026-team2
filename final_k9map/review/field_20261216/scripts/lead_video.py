"""Replay video of a two-car field drive from the recording (read only, no simulation): left, the LiDAR around our car (heading up);
right, both cars on the map and the live numbers. Real time, 20 frames/s.
usage: lead_video.py BAG TRACK.npz LEAD.npz MAP.png T0 T1 OUT.mp4 [EVENTS.json]   EVENTS = [[t0, t1, "text", "kind"], ...] (bag seconds)
env LAPS = comma separated s=0 crossing times (for the lap number), STILL = write this frame as OUT.png and stop"""
import sys, os, math, json, subprocess, numpy as np, cv2, imageio_ffmpeg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import real_vs_sim_scan as X; Z = X.Z
from scipy.ndimage import distance_transform_edt as edt
from PIL import Image, ImageDraw, ImageFont
F = Z.F; X0, X1, HW = F.BOX; W, H, VW = 1280, 720, 700; FPS = 20
BG, WALL, FREE, GRID = (22, 22, 24), (74, 76, 82), (34, 35, 39), (52, 54, 60); OWN, LEAD, PT, RED, TXT, DIM = (51, 140, 237), (240, 120, 45), (196, 204, 214), (235, 80, 80), (240, 240, 240), (158, 162, 170)
ft = lambda n, b=False: ImageFont.truetype('/usr/share/fonts/truetype/nanum/NanumSquare%s.ttf' % ('B' if b else 'R'), n)
f13, f15, f18, f30, f44 = ft(15), ft(17), ft(20, 1), ft(30, 1), ft(46, 1)
b, npz, lnp, mp, T0, T1, out = sys.argv[1:8]; T0, T1 = float(T0), float(T1); EV = json.load(open(sys.argv[8])) if len(sys.argv) > 8 else []; LAPS = [float(x) for x in os.environ.get('LAPS', '').split(',') if x]
d = F.load(os.path.join(os.path.expanduser('~/projects'), b)); L = np.load(lnp)['L']; st = d['scan_t'] - d['scan_t'][0]; th = d['amin'] + d['inc'] * np.arange(d['scan'].shape[1])
im = np.asarray(Image.open(mp).convert('L'))[::-1]; free = (im > 128).astype(np.uint8); X.DT = edt(free) * Z.RES; fit = np.load(npz)['A'][:, 6]
# big map once, 80 px/m, for the car view (x right = map x, y up = row index)
SC = 80.; k = SC * Z.RES; base = np.where(free[..., None] > 0, np.uint8(FREE), np.uint8(WALL)).astype(np.uint8)
def car_view(p):     # heading up, our LiDAR at (VW/2, 520)
    c, s = math.cos(p[2]), math.sin(p[2]); cx, cy = VW / 2, 520.
    # screen (u, v) <- body (x fwd, y left): u = cx - y*SC, v = cy - x*SC ; body <- map
    A = np.array([[SC * s, -SC * c, cx - SC * (p[0] * s - p[1] * c)], [-SC * c, -SC * s, cy + SC * (p[0] * c + p[1] * s)]])
    M = A @ np.array([[Z.RES, 0, Z.OX + Z.RES / 2], [0, Z.RES, Z.OY + Z.RES / 2], [0, 0, 1.]]); return cv2.warpAffine(base, M, (VW, H), flags=cv2.INTER_LINEAR, borderValue=WALL), A
occ_y, occ_x = np.where(free > 0); x0, x1, y0, y1 = [Z.OX + occ_x.min() * Z.RES, Z.OX + occ_x.max() * Z.RES, Z.OY + occ_y.min() * Z.RES, Z.OY + occ_y.max() * Z.RES]
MW, MH, MX, MY = W - VW - 48, 330, VW + 24, 60; ms = min(MW / (x1 - x0), MH / (y1 - y0)); rot = False
def m2(x, y): return MX + (MW - ms * (x1 - x0)) / 2 + ms * (np.asarray(x) - x0), MY + (MH + ms * (y1 - y0)) / 2 - ms * (np.asarray(y) - y0)
mini = np.full((H, W, 3), BG, np.uint8); c = cv2.findContours(free, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)[0]
for g in c:
    u, v = m2(Z.OX + (g[:, 0, 0] + .5) * Z.RES, Z.OY + (g[:, 0, 1] + .5) * Z.RES); cv2.polylines(mini, [np.round(np.c_[u, v] * 8).astype(np.int32)], True, (128, 132, 140), 1, cv2.LINE_AA, 3)
tx = Image.fromarray(mini); q = ImageDraw.Draw(tx); q.text((MX, 22), '전체 지도', font=f18, fill=TXT); q.text((MX + 100, 26), '파랑 = 우리 차, 주황 = 앞차', font=f13, fill=DIM)
for lab, x, y in (('우리 바퀴 속도', 0, 0), ('명령 속도', 190, 0), ('조향', 380, 0), ('앞차까지', 0, 120), ('앞차 속도', 190, 120), ('차체 최소 여유', 380, 120)): q.text((MX + x, 430 + y), lab, font=f15, fill=DIM)
mini = np.asarray(tx)
tt = L[:, 0]; fr = np.flatnonzero((tt >= T0) & (tt <= T1)); n = int((T1 - T0) * FPS); lv = lead_v = np.full(len(L), np.nan); fin = np.isfinite(L[:, 10])
for a in np.flatnonzero(fin):
    m = fin & (abs(tt - tt[a]) < .4) & (L[:, 18] == L[a, 18])
    if m.sum() > 5: P = [np.polyfit(tt[m] - tt[a], L[m, j], 1)[0] for j in (10, 11)]; lv[a] = math.hypot(*P)
ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '25', '-g', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
def box(img, A, p, x0, x1, hw, col, th_=2):
    P = np.array([[x1, hw], [x1, -hw], [x0, -hw], [x0, hw]]); u = A[0, 0] * 0; pts = np.c_[VW / 2 - P[:, 1] * SC, 520 - P[:, 0] * SC]; cv2.polylines(img, [np.round(pts * 8).astype(np.int32)], True, col, th_, cv2.LINE_AA, 3)
for f in range(n):
    t = T0 + f / FPS; a = int(np.argmin(abs(tt - t))); w = L[a]; i = int(np.argmin(abs(st - w[0]))); fresh = abs(tt[a] - t) < .8; p = w[3:6]
    img = mini.copy(); V, A = car_view(p); r = d['scan'][i].astype(float); ok = np.isfinite(r) & (r > .05) & (r < 9); x, y = r * np.cos(th), r * np.sin(th)
    near = np.zeros(len(r), bool)
    if fin[a]: cc, ss = math.cos(p[2]), math.sin(p[2]); gx, gy = p[0] + cc * x - ss * y, p[1] + ss * x + cc * y; near = ok & (np.hypot(gx - w[10], gy - w[11]) < .36) & (r < np.interp(th, X.ANG, X.cast(p)) - .2)
    for m, col, rad in ((ok & ~near, PT, 2), (near, LEAD, 4)):
        for u, v in np.round(np.c_[VW / 2 - y[m] * SC, 520 - x[m] * SC] * 8).astype(int):
            if 0 <= u < VW * 8 and 0 <= v < H * 8: cv2.circle(V, (u, v), rad * 8, col, -1, cv2.LINE_AA, 3)
    sd = w[8]                                              # commanded steer as the arc of a 0.33 m wheelbase
    s_ = np.linspace(0, 1.6, 30); kap = math.tan(sd) / .33; xs = np.where(abs(kap) > 1e-3, np.sin(kap * s_) / (kap + 1e-9), s_); ys = np.where(abs(kap) > 1e-3, (1 - np.cos(kap * s_)) / (kap + 1e-9), 0)
    cv2.polylines(V, [np.round(np.c_[VW / 2 - ys * SC, 520 - xs * SC] * 8).astype(np.int32)], False, (120, 180, 245), 2, cv2.LINE_AA, 3)
    box(V, A, p, X0, X1, HW, OWN, 3); img[:, :VW] = V
    cv2.rectangle(img, (VW, 0), (VW + 1, H), GRID, -1)
    for src, col in ((L[max(0, a - 60):a + 1, 3:5], OWN), (L[max(0, a - 60):a + 1, 10:12], LEAD)):
        g = src[np.isfinite(src[:, 0])]
        if len(g): u, v = m2(g[:, 0], g[:, 1]); [cv2.circle(img, (int(uu * 8), int(vv * 8)), 12, col, -1, cv2.LINE_AA, 3) for uu, vv in zip(u, v)]; 
        if len(g) and (src is not None) and np.isfinite(src[-1, 0]): cv2.circle(img, (int(u[-1]), int(v[-1])), 7, col, -1, cv2.LINE_AA); cv2.circle(img, (int(u[-1]), int(v[-1])), 8, (255, 255, 255), 1, cv2.LINE_AA)
    I = Image.fromarray(img); q = ImageDraw.Draw(I)
    num = lambda x_, y_, s_, unit, col=TXT: (q.text((MX + x_, 454 + y_), s_, font=f44, fill=col), q.text((MX + x_ + q.textlength(s_, font=f44) + 6, 478 + y_), unit, font=f15, fill=DIM))
    num(0, 0, '%.1f' % max(w[6], 0), 'm/s'); num(190, 0, '%.1f' % max(w[7], 0), 'm/s'); num(380, 0, '%+.2f' % sd, 'rad')
    if fin[a] and w[14] < 6: num(0, 120, '%.2f' % w[14], 'm', LEAD)
    else: q.text((MX, 586), '안 보임', font=f30, fill=DIM)
    if np.isfinite(lv[a]): num(190, 120, '%.1f' % lv[a], 'm/s')
    else: q.text((MX + 190, 586), '–', font=f30, fill=DIM)
    num(380, 120, '%.0f' % (100 * w[9]), 'cm', RED if w[9] < .03 else TXT)
    lp = [x for x in LAPS if x <= t]; q.text((20, 16), '%.1f초' % (t - T0), font=f30, fill=TXT); q.text((20, 56), '%s · 출발선에서 %.0f m' % ('%d바퀴째' % max(len(lp), 1), w[1]), font=f15, fill=DIM)
    if not fresh: q.text((20, 80), '위치를 찾지 못한 구간', font=f13, fill=RED)
    for e0, e1, m_, kind in EV:
        if e0 <= t <= e1: q.rounded_rectangle((20, H - 62, 20 + q.textlength(m_, font=f18) + 28, H - 22), 8, fill=(150, 40, 40) if kind == 'bad' else (44, 92, 150) if kind == 'info' else (150, 92, 20)); q.text((34, H - 53), m_, font=f18, fill=(255, 255, 255)); break
    ff.stdin.write(np.asarray(I).tobytes())
    if os.environ.get('STILL') and f == int(os.environ['STILL']): I.save(out + '.png'); break
ff.stdin.close(); ff.wait(); print('wrote', out, n, 'frames', os.path.getsize(out) // 1024, 'kB')
