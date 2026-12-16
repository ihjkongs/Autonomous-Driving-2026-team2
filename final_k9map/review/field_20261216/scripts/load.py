import sys, glob, struct, numpy as np, pickle
sys.path[:0] = ['/home/jiwon/projects/Autonomous-Driving-final-k9map/final_k9map/tools']
import guard_bag_replay as GB
import final_bag_check as FB

def load(bagdir):
    db = sorted(glob.glob(bagdir + '/*.db3'))[0]
    c = GB.connect(db)
    out = {}
    t0 = None
    def T(rows):
        return np.array([r[0] for r in rows], float) * 1e-9
    D = GB.rows(c, '/drive'); out['drive_t'] = T(D); out['drive'] = np.array([FB.parse_drive(bytes(x)) for _, x in D])
    P = GB.rows(c, '/agent/prediction'); out['pred_t'] = T(P); out['pred'] = np.array([FB.parse_drive(bytes(x)) for _, x in P]).reshape(-1, 2)
    N = GB.rows(c, '/agent/nominal_command'); out['nom_t'] = T(N); out['nom'] = np.array([FB.parse_drive(bytes(x)) for _, x in N]).reshape(-1, 2)
    S = GB.rows(c, '/commands/servo/position'); out['servo_t'] = T(S); out['servo'] = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in S])
    M = GB.rows(c, '/commands/motor/speed'); out['erpm_t'] = T(M); out['erpm'] = np.array([struct.unpack_from('<d', bytes(x), 4)[0] for _, x in M])
    O = GB.rows(c, '/odom'); out['odom_t'] = T(O); out['odom_v'] = np.array([GB.parse_odom(bytes(x)) for _, x in O])
    L = GB.rows(c, '/rosout'); out['log'] = [(r[0] * 1e-9,) + FB.parse_log(bytes(r[1])) for r in L]
    C = GB.rows(c, '/agent/control'); out['ctl'] = [(r[0] * 1e-9, FB.cdr_string(bytes(r[1]), 4)[0]) for r in C]
    A = GB.rows(c, '/agent/assist_status'); out['assist'] = [(r[0] * 1e-9, FB.cdr_string(bytes(r[1]), 4)[0]) for r in A]
    SC = GB.rows(c, '/scan'); out['scan_t'] = T(SC)
    sc = [GB.parse_scan(bytes(x)) for _, x in SC]
    out['amin'], out['inc'] = sc[0][0], sc[0][1]
    out['scan'] = np.array([s[4] for s in sc], np.float32)
    t0 = out['scan_t'][0]
    out['t0'] = t0
    return out

if __name__ == '__main__':
    for name, b in (('c3', '/home/jiwon/projects/drive_final_B_cson_limit3_a4_d7_cpu_20261216_101101'), ('c5', '/home/jiwon/projects/drive_final_B_cson_limit5_a4_d7_cpu_20261216_101442')):
        d = load(b)
        pickle.dump(d, open('/tmp/claude-1000/s/723778740543/scratchpad/field/%s.pkl' % name, 'wb'))
        print(name, {k: (v.shape if hasattr(v, 'shape') else len(v) if isinstance(v, list) else v) for k, v in d.items()})
