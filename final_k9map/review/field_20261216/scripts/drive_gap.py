"""녹화의 /drive 공백을 노드 멈춤과 수신 지연으로 나눠 잰다 (읽기 전용).

사용: python3 drive_gap.py BAG_DIR [BAG_DIR ...]
- 메시지 안 시각(header.stamp) 간격 = agent_node가 실제로 안 보낸 시간. L 전에는 보낸 시각, L 뒤에는 쓴 스캔의 시각이다.
- 받은 시각 간격 = 녹화 프로그램이 받은 간격. 런처(race_final.py)는 새 /drive가 0.2초 넘게 없으면 주행을 끝낸다.
"""
import glob, sqlite3, struct, sys


def load(c, tid):
    out = []
    for s, d in c.execute('select timestamp,data from messages where topic_id=? order by timestamp', (tid,)):
        sec, ns = struct.unpack_from('<iI', d, 4)
        out.append((s/1e9, sec+ns/1e9))
    return out


def top(v, t0, n=3):
    return ', '.join('%.3f초(%.1f)' % (b-a, a-t0) for a, b in sorted(zip(v, v[1:]), key=lambda p: p[0]-p[1])[:n])


for d in sys.argv[1:]:
    for f in sorted(glob.glob(d.rstrip('/')+'/*.db3')):
        c = sqlite3.connect('file:'+f+'?mode=ro', uri=True)
        ids = dict(c.execute('select name,id from topics'))
        print(f.split('/')[-2])
        t0 = c.execute('select min(timestamp) from messages').fetchone()[0]/1e9
        first = c.execute('select min(timestamp) from messages where topic_id=?', (ids['/agent/prediction'],)).fetchone()[0]/1e9
        print('  첫 출발 %.1f초. 괄호는 녹화 시작부터의 초' % (first-t0))
        for t in ('/drive', '/scan', '/sensors/core'):
            r = load(c, ids[t])
            print('  %-14s 보낸 간격 최대 %s | 받은 간격 최대 %s' % (t, top([x[1] for x in r], t0), top([x[0] for x in r], t0)))
