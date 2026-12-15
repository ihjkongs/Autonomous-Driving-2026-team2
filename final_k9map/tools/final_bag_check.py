#!/usr/bin/env python3
"""Quick check of a real-car drive bag (laptop only, bags opened read-only with sqlite immutable=1).

    python final_bag_check.py BAG_DIR [BAG_DIR ...] [--json OUT.json]

Per bag it reports
  settings  model, closestop on/off, cap and accel/decel from BAG_settings/runtime.json (written by final.sh record)
  wrapper   whether the close-range stop wrapper was active: 'Close-range stop enabled' in rosout or in BAG_settings/launch.log
            (the node logs it at start, usually before recording begins, so the launch.log copy is the normal evidence)
  run       time with commanded speed > 0.3 m/s, /drive rate
  speed     /drive commanded speed max and p95 (the command after the node's speed limiter, NOT ground speed)
            /odom twist.linear.x max = wheel-converted speed (ERPM/gain); under slip this is not the car's ground speed
  stops     close-range stop engagements: /agent/assist_status 'blocked_close' and the rosout warn lines with v_prev and beams
  wobble    steering wobble on straight-like stretches, same formula as the sim (hj_gate97j.wobble / mzK_select):
            hp = steer - centred 0.525 s moving average (40 Hz resampled), hp_rms (rad) and sign_rate (hysteresis 0.002 rad
            sign changes of hp per second), 10 samples trimmed at both ends of each stretch.
            The car has no track position here, so a stretch is "straight-like" when |0.525 s average steer| <= 0.06 rad and
            command speed >= 1.5 m/s for >= 1.5 s (the sim uses the top straight by arc length). Compare bags with each
            other (e.g. the new model against a K9 bag on the same tape), not 1:1 with the sim numbers.
  laps      lap times without a map: LiDAR scene recurrence. Each /scan becomes a 135-value descriptor (log range, every 8th
            beam); a reference scene is taken 2-12 s after the car starts moving (tried every 0.5 s, the one whose revisits are
            most clearly separated from look-alike places wins); passes = minima of the 0.5 s window distance to it; a lap is the
            time between passes at that same place. Checked on qualifying bags against the scan-matched trajectory
            (k9_847_vs_838_20261215): every lap within 0.08 s. Laps 1.4x longer or 0.7x shorter than the median are flagged
            (stop, hand restart or a missed pass). separation < 2 means the reference scene was not distinctive: do not trust.
            Times are seconds from the first message in the bag.
No ROS needed. Nothing is written except --json.
"""
import argparse, glob, json, os, sqlite3, struct, sys
import numpy as np

HZ = 40.0
WIN, TRIM, DB = 21, 10, 0.002
STRAIGHT_MA, STRAIGHT_V, STRAIGHT_MIN_S = 0.06, 1.5, 1.5
Q = "select m.timestamp, m.data from messages m join topics t on m.topic_id=t.id where t.name=? order by m.timestamp"


def connect(bag):
    dbs = sorted(glob.glob(os.path.join(bag, '*.db3')))
    if len(dbs) != 1:
        sys.exit('[FAIL] %s: expected one .db3, found %d' % (bag, len(dbs)))
    return sqlite3.connect('file:%s?immutable=1' % os.path.abspath(dbs[0]), uri=True)


def rows(c, topic):
    return c.execute(Q, (topic,)).fetchall()


def cdr_string(b, o):
    o = (o + 3) & ~3
    n = struct.unpack_from('<I', b, o)[0]
    return b[o + 4:o + 4 + n - 1].decode('utf-8', 'replace'), o + 4 + n


def parse_drive(b):
    o = 4 + 8
    _, o = cdr_string(b, o)
    o = (o + 3) & ~3
    steer, _, speed = struct.unpack_from('<3f', b, o)
    return steer, speed


def parse_odom_vx(b):
    o = 4 + 8
    _, o = cdr_string(b, o)
    _, o = cdr_string(b, o)
    o = 4 + ((o - 4 + 7) & ~7)
    return struct.unpack_from('<d', b, o + 7 * 8 + 36 * 8)[0]


def parse_log(b):
    level = b[12]
    name, o = cdr_string(b, 13)
    msg, o = cdr_string(b, o)
    return level, name, msg


def wobble(t, steer, speed):
    """sim formula on straight-like stretches; t in s, 40 Hz resampled inside."""
    if len(t) < 2:
        return dict(n_pass=0)
    g = np.arange(t[0], t[-1], 1 / HZ)
    st = np.interp(g, t, steer)
    v = np.interp(g, t, speed)
    k = np.ones(WIN) / WIN
    ma = np.convolve(np.pad(st, WIN // 2, mode='edge'), k, 'valid')
    m = (np.abs(ma) <= STRAIGHT_MA) & (v >= STRAIGHT_V)
    idx = np.flatnonzero(m)
    H, flips, dur, passes = [], 0, 0.0, []
    for seg in (np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []):
        if len(seg) < STRAIGHT_MIN_S * HZ:
            continue
        x = st[seg]
        hp = (x - np.convolve(np.pad(x, WIN // 2, mode='edge'), k, 'valid'))[TRIM:-TRIM]
        if len(hp) < 20:
            continue
        H.append(hp)
        dur += len(hp) / HZ
        state = 0
        f = 0
        for y in hp:
            if y > DB and state <= 0:
                f += state < 0
                state = 1
            elif y < -DB and state >= 0:
                f += state > 0
                state = -1
        flips += f
        passes.append(dict(t0=round(float(g[seg[0]]), 2), dur_s=round(len(hp) / HZ, 2),
                           hp_rms=round(float(np.sqrt(np.mean(hp ** 2))), 5), v_mean=round(float(v[seg].mean()), 2)))
    if not H:
        return dict(n_pass=0)
    h = np.concatenate(H)
    return dict(n_pass=len(H), dur_s=round(dur, 2), hp_rms=round(float(np.sqrt(np.mean(h ** 2))), 5),
                sign_rate=round(flips / dur, 3), passes=passes)


def parse_scan_desc(b):
    """LaserScan CDR -> 135-value descriptor log1p(clip(range, 0.05, 12))[::8] of the first 1080 beams."""
    _, o = cdr_string(b, 4 + 8)
    o = (o + 3) & ~3
    o += 28
    n = struct.unpack_from('<I', b, o)[0]
    r = np.frombuffer(b, '<f4', min(n, 1080), o + 4).astype(np.float32)
    r = np.nan_to_num(r, nan=12, posinf=12, neginf=0.05)
    return np.log1p(np.clip(r, 0.05, 12))[::8]


def window_dist(desc, ref, W=10, step=2):
    n = len(desc)
    out = np.zeros(n)
    cnt = 0
    for k in range(-W, W + 1, step):
        if ref + k < 0 or ref + k >= n:
            continue
        d = np.full(n, np.nan)
        lo, hi = max(0, -k), min(n, n - k)
        d[lo:hi] = np.abs(desc[lo + k:hi + k] - desc[ref + k]).mean(1)
        out += d
        cnt += 1
    return out / cnt


def pass_minima(ts, dist, gap=2.0, pct=30):
    ok = np.isfinite(dist)
    thr = np.percentile(dist[ok], pct)
    cand = np.flatnonzero(ok & (dist < thr))
    P = []
    for grp in np.split(cand, np.flatnonzero(np.diff(ts[cand]) > gap) + 1):
        if len(grp):
            P.append(grp[np.argmin(dist[grp])])
    return np.array(P, int)


def laps(ts, desc, v, ref_from=2.0, ref_span=10.0, ref_step=0.5):
    mov = np.flatnonzero(v > 1.0)
    if len(mov) < 200:
        return dict(error='too little motion')
    best = None
    for tr in np.arange(ts[mov[0]] + ref_from, ts[mov[0]] + ref_from + ref_span, ref_step):
        ref = int(np.argmin(np.abs(ts - tr)))
        if v[ref] < 1.0:
            continue
        dist = window_dist(desc, ref)
        dist[v < 0.5] = np.nan
        P = pass_minima(ts, dist)
        P = P[P != ref]
        if len(P) < 2:
            continue
        d = np.sort(dist[P])
        r = d[1:] / np.maximum(d[:-1], 1e-6)
        k = int(np.argmax(r))
        if k + 1 < 2:
            continue
        if best is None or r[k] > best[0]:
            best = (r[k], ref, P[dist[P] <= d[k]], d[k], d[k + 1])
    if best is None:
        return dict(error='no recurring scene found (fewer than 2 laps?)')
    sep, ref, P, lo, hi = best
    pt = ts[np.sort(np.r_[ref, P])]
    lt = np.diff(pt)
    med = float(np.median(lt))
    flags = ['%.1f-%.1f s: %.2f s (median x%.2f)' % (pt[i], pt[i + 1], lt[i], lt[i] / med)
             for i in range(len(lt)) if lt[i] > 1.4 * med or lt[i] < 0.7 * med]
    return dict(ref_t=round(float(ts[ref]), 2), separation=round(float(sep), 2), match_max=round(float(lo), 4),
                next_nonmatch=round(float(hi), 4), pass_t=[round(float(x), 2) for x in pt],
                lap_s=[round(float(x), 2) for x in lt], flags=flags)


def check(bag):
    c = connect(bag)
    d = rows(c, '/drive')
    if not d:
        return dict(bag=bag, error='no /drive messages')
    t = np.array([r[0] for r in d], float) * 1e-9
    sv = np.array([parse_drive(r[1]) for r in d], float)
    t0 = c.execute('select min(timestamp) from messages').fetchone()[0] * 1e-9
    steer, speed = sv[:, 0], sv[:, 1]
    run = speed > 0.3
    out = dict(bag=os.path.basename(os.path.normpath(bag)), duration_s=round(float(t[-1] - t0), 1),
               drive_hz=round(float(1 / np.median(np.diff(t))), 1),
               run_s=round(float(np.sum(np.diff(t)[run[:-1]])), 1),
               cmd_speed_max=round(float(speed.max()), 2), cmd_speed_p95=round(float(np.percentile(speed[run], 95)), 2) if run.any() else None)
    od = rows(c, '/odom')
    if od:
        vx = np.array([parse_odom_vx(r[1]) for r in od])
        out['wheel_speed_max'] = round(float(vx.max()), 2)
    wrapper, stops, notes = None, [], []
    for ts, b in rows(c, '/rosout'):
        level, name, msg = parse_log(b)
        if 'Close-range stop enabled' in msg:
            wrapper = msg[:200]
        elif 'Close-range stop engaged' in msg:
            stops.append(dict(t=round(ts * 1e-9 - t0, 2), log=msg[:120]))
        elif level >= 30 or any(k in msg for k in ('model', 'Model', 'speed limit', 'max_speed')) and not msg.startswith('scan='):
            notes.append('%.1f %s: %s' % (ts * 1e-9 - t0, name, msg[:140]))
    status = []
    for ts, b in rows(c, '/agent/assist_status'):
        s, _ = cdr_string(b, 4)
        status.append((round(ts * 1e-9 - t0, 2), s))
    sdir = os.path.normpath(bag) + '_settings'
    rt = os.path.join(sdir, 'runtime.json')
    if os.path.exists(rt):
        with open(rt) as f:
            j = json.load(f)
        out['settings'] = {k: j.get(k) for k in ('model', 'closestop', 'cap_mps', 'acceleration_mps2', 'deceleration_mps2', 'policy_sha256')}
    lg = os.path.join(sdir, 'launch.log')
    if wrapper is None and os.path.exists(lg):
        with open(lg, errors='replace') as f:
            for line in f:
                if 'Close-range stop enabled' in line:
                    wrapper = 'launch.log: ' + line.strip()[:200]
                    break
    out['closestop_wrapper'] = wrapper
    out['closestop_status'] = status
    out['closestop_engaged'] = sum(1 for _, s in status if s == 'blocked_close')
    out['closestop_logs'] = stops
    out["wobble"] = wobble(t - t0, steer, speed)
    sc = rows(c, '/scan')
    if sc:
        tsc = np.array([r[0] for r in sc], float) * 1e-9 - t0
        desc = np.array([parse_scan_desc(r[1]) for r in sc])
        out['laps'] = laps(tsc, desc, np.interp(tsc, t - t0, speed))
    else:
        out['laps'] = dict(error='no /scan messages')
    out['rosout_notes'] = notes[:30]
    return out


def show(r):
    if 'error' in r:
        print('[FAIL] %s: %s' % (r['bag'], r['error']))
        return
    w = r['wobble']
    print('== %s' % r['bag'])
    print('  기록 %.1f s, 명령속도>0.3 구간 %.1f s, /drive %.1f Hz' % (r['duration_s'], r['run_s'], r['drive_hz']))
    print('  명령속도(제한기 후) 최대 %.2f, p95 %s m/s; 바퀴 환산 최대 %s m/s (지면 속도 아님)' % (
        r['cmd_speed_max'], r['cmd_speed_p95'], r.get('wheel_speed_max')))
    st = r.get('settings')
    if st:
        print('  설정: 모델 %s, 근접 정지 %s, 상한 %s, 가속 %s, 감속 %s' % (
            st['model'], st['closestop'], st['cap_mps'], st['acceleration_mps2'], st['deceleration_mps2']))
    else:
        print('  설정: _settings/runtime.json 없음')
    print('  근접 정지 래퍼: %s' % ('켜짐' if r['closestop_wrapper'] else '시작 로그 없음(래퍼 미사용이거나 rosout·launch.log에 기록 없음)'))
    print('  근접 정지 작동: %d회 %s' % (r['closestop_engaged'], ' '.join('%.1fs' % e['t'] for e in r['closestop_logs'])))
    if w.get('n_pass'):
        print('  직선 흔들림: hp_rms %.4f rad, sign_rate %.2f /s (직선 추정 %d구간, %.1f s)' % (
            w['hp_rms'], w['sign_rate'], w['n_pass'], w['dur_s']))
    else:
        print('  직선 흔들림: 직선 추정 구간 없음')
    L = r['laps']
    if 'error' in L:
        print('  랩: 계산 못 함(%s)' % L['error'])
    else:
        lt = L['lap_s']
        print('  랩(LiDAR 재방문, 기준 %.1f s, 구분 %.1f%s): %d랩 %s' % (
            L['ref_t'], L['separation'], '' if L['separation'] >= 2 else ' 약함: 믿지 말 것', len(lt), ' '.join('%.2f' % x for x in lt)))
        if lt:
            print('    최소 %.2f / 중앙 %.2f / 최대 %.2f s' % (min(lt), float(np.median(lt)), max(lt)))
        for f in L['flags']:
            print('    확인: %s (정지·손으로 재출발·통과 놓침)' % f)
    for n in r['rosout_notes'][:8]:
        print('  log %s' % n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bags', nargs='+')
    ap.add_argument('--json')
    a = ap.parse_args()
    res = [check(b) for b in a.bags]
    for r in res:
        show(r)
    if a.json:
        with open(a.json, 'w') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print('[OK] %s' % a.json)


if __name__ == '__main__':
    main()
