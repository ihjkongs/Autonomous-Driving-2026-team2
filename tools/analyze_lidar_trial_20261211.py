"""Compare the failed Dec11 recording with the successful Dec8 cap6 recording.

Reads original SQLite bags without modification. All latency values are bag
receive-time observations, not instrumented GPU timings or wheel-angle feedback.
Requires extracted.npz/extraction.json/lidar_motion.npy from analyze_response_drive.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'maps/qualifying_20261201/scripts'))
from reader import Reader

NAMES = ['drive_model24_exit_limit6_20261211_121839',
         'drive_model24_exit_limit6_20261208_143730']


def stats(x):
    x = np.asarray(x)
    x = x[np.isfinite(x)]
    if not len(x):
        return None
    return dict(n=int(len(x)), minimum=float(x.min()), median=float(np.median(x)),
                p95=float(np.quantile(x, .95)), maximum=float(x.max()))


def segments(t, mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)
    return [[float(t[a]), float(t[b-1])] for a, b in edges]


def raw_scan_contract(bag):
    db = next(bag.glob('*.db3'))
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True)
    tid = con.execute("SELECT id FROM topics WHERE name='/scan'").fetchone()[0]
    signatures = {}
    for payload, in con.execute('SELECT data FROM messages WHERE topic_id=?', (tid,)):
        r = Reader(payload)
        h = r.header()
        signature = (h['frame'], *[r.f() for _ in range(7)], r.u())
        signatures[signature] = signatures.get(signature, 0)+1
    con.close()
    return [dict(frame=k[0], values=list(k[1:-1]), rays=k[-1], count=v)
            for k, v in signatures.items()]


def load(name):
    analysis = ROOT.parent/(name+'_analysis')
    z = dict(np.load(analysis/'extracted.npz'))
    info = json.loads((analysis/'extraction.json').read_text())
    summary = json.loads((analysis/'summary.json').read_text())
    motion = np.load(analysis/'lidar_motion.npy')
    meta = info['scan_metadata']
    angles = meta['angle_min']+np.arange(z['ranges'].shape[1])*meta['angle_increment']
    r = z['ranges']
    front = np.quantile(r[:, abs(angles)<np.deg2rad(10)], .1, axis=1)
    broad = np.quantile(r[:, abs(angles)<np.pi/3], .02, axis=1)
    start = float(z['_agent_prediction'][0, 0])
    close = segments(z['t'], (front<.3) & (z['t']>start))
    persistent = [s for s in close if s[1]-s[0]>.5]
    end = persistent[0][0] if persistent else float(z['_agent_prediction'][-1, 0])
    scans = (z['t']>=start) & (z['t']<end)
    lookup = {int(h):i for i,h in enumerate(z['stamp'])}
    latencies = {}
    for topic in ('_agent_nominal_command', '_agent_prediction', '_drive', '_ackermann_cmd'):
        a = z[topic]
        pairs = [(i, lookup[int(h)]) for i,h in enumerate(z[topic+'_headers'])
                 if int(h) in lookup and start<=a[i, 0]<end]
        pairs = np.asarray(pairs)
        latency = a[pairs[:, 0], 0]-z['t'][pairs[:, 1]]
        behind = np.searchsorted(z['t'], a[pairs[:, 0], 0], side='right')-1-pairs[:, 1]
        latencies[topic] = dict(seconds=stats(latency), newer_scans_already_recorded=stats(behind))
    pr = z['_agent_prediction']
    predids = np.array([lookup[int(h)] for h in z['_agent_prediction_headers']])
    age = pr[:, 0]-z['t'][predids]
    selected = (pr[:, 0]>=start) & (pr[:, 0]<end)
    pred_to_ack = {int(h):t for h,t in zip(z['_ackermann_cmd_headers'], z['_ackermann_cmd'][:, 0])}
    downstream = [pred_to_ack[int(h)]-t for h,t in zip(z['_agent_prediction_headers'][selected], pr[selected, 0])
                  if int(h) in pred_to_ack]
    bad = (~np.isfinite(r)) | (r<meta['range_min']) | (r>meta['range_max'])
    invalid_front = bad[:, abs(angles)<np.pi/4].mean(1)
    fitmask = ((motion[:, 0]>start+1) & (motion[:, 0]<end-.45) &
               (motion[:, 5]<.04) & (motion[:, 7]<40) &
               (motion[:, 8]>.7) & (motion[:, 8]<4) & (abs(motion[:, 9])<5))
    mm = motion[fitmask]
    delays = np.arange(0., .301, .005)
    steering = np.array([np.interp(mm[:, 0]-d, pr[:, 0], pr[:, 1]) for d in delays])
    common = np.all(abs(steering)<.4, axis=0)
    fits = []
    for lag, steer in zip(delays, steering):
        x = mm[common, 8]*np.tan(steer[common])/.35
        y = mm[common, 9]
        gain = float(x@y/max(x@x, 1e-9))
        fits.append(dict(lag_s=float(lag), gain=gain, rmse_radps=float(np.sqrt(np.mean((gain*x-y)**2))),
                         samples=int(len(x))))
    best = min(fits, key=lambda x:x['rmse_radps'])
    c = z['core']
    post = (c[:, 0]>end+1) & (c[:, 0]<pr[-1, 0]-.5)
    postpr = (pr[:, 0]>end+1) & (pr[:, 0]<pr[-1, 0]-.5)
    postmotion = (motion[:, 0]>end+1) & (motion[:, 0]<pr[-1, 0]-.5) & (motion[:, 5]<.04)
    sign = np.sign(pr[selected, 1][abs(pr[selected, 1])>.05])
    receive_age = z['t']-(z['stamp']-info['start_unix_ns'])/1e9
    result = dict(bag=name, database_sha256=info['database_sha256'],
        start_kst=datetime.fromtimestamp(info['start_unix_ns']/1e9, timezone(timedelta(hours=9))).isoformat(),
        scan_contract=raw_scan_contract(ROOT.parent/name),
        first_prediction_bag_s=start, analyzed_before_sustained_proximity_bag_s=end,
        proximity_is_not_proven_impact_time=True,
        front_10deg_p10_below_0p3m_intervals_bag_s=close,
        front_120deg_p02_below_0p15m_intervals_bag_s=segments(z['t'], (broad<.15)&(z['t']>start)),
        input_interval_s=stats(np.diff(z['t'])), scan_header_interval_s=stats(np.diff(z['stamp'])/1e9),
        scan_receive_minus_header_s=stats(receive_age),
        prediction_interval_s=stats(np.diff(pr[selected, 0])),
        scan_receive_to_command=latencies, prediction_to_mux_receive_s=stats(downstream),
        invalid_beams_before_persistent_proximity=dict(all_fraction=stats(bad[scans].mean(1)),
            front90_fraction=stats(invalid_front[scans]), nan_count=int(np.isnan(r).sum()),
            overrange_distinct_values=np.unique(r[r>meta['range_max']]).tolist(),
            first_to_last_worst_front90_bag_s=float(z['t'][np.flatnonzero(scans)[np.argmax(invalid_front[scans])]])),
        command_chain_matches=summary['exact_header_matches'], conversion_fits=summary['conversion_fits'],
        faults=summary['faults_all'],
        command_steering_before_proximity=dict(min_rad=float(pr[selected, 1].min()),
            max_rad=float(pr[selected, 1].max()), sign_reversals_over_0p05=int(np.sum(sign[1:]*sign[:-1]<0))),
        exploratory_scan_motion_fit=best,
        fit_limits='Uncontrolled closed-loop fit, no measured wheel angle/IMU; lag is relative to recorded command time. Not a calibrated servo delay.',
        post_proximity=dict(command_mps=stats(pr[postpr, 2]), ERPM3350_mps=stats(c[post, 8]/3350),
            motor_current_a=stats(c[post, 3]), scan_motion_mps=stats(motion[postmotion, 8])),
        logs=info['logs'])
    return dict(z=z, info=info, summary=summary, motion=motion, report=result,
                start=start, end=end, front=front, invalid_front=invalid_front, age=age, angles=angles)


def settings_comparison():
    settings = [ROOT.parent/(n+'_settings') for n in NAMES]
    keys = ('speed_to_erpm_gain', 'speed_to_erpm_offset',
            'steering_angle_to_servo_gain', 'steering_angle_to_servo_offset')
    configs = [yaml.safe_load((p/'vesc.yaml').read_text())['/**']['ros__parameters'] for p in settings]
    agents = [next(iter(yaml.safe_load((p/'agent_node.actual.yaml').read_text()).values()))['ros__parameters'] for p in settings]
    allkeys = set(agents[0]) | set(agents[1])
    return dict(policy_sha256=[(p/'policy_sha256.txt').read_text().split()[0] for p in settings],
        git_commit=[(p/'git_commit.txt').read_text().strip() for p in settings],
        calibration=[{k:cfg[k] for k in keys} for cfg in configs],
        different_agent_parameters={k:[agents[0].get(k),agents[1].get(k)] for k in sorted(allkeys)
                                    if agents[0].get(k)!=agents[1].get(k)})


def plots(now, old, path):
    fig, axes = plt.subplots(5, 1, figsize=(15, 16), constrained_layout=True)
    for run, label, color in [(now, 'Dec11 failed run', '#b63d33'), (old, 'Dec8 reference', '#2674a5')]:
        pr = run['z']['_agent_prediction']
        k = (pr[:,0]-run['start']<21)
        axes[0].plot(pr[k,0]-run['start'], run['age'][k]*1000, label=label, color=color, alpha=.8)
    axes[0].axhline(25, color='gray', ls='--', label='25ms input period (not a latency safety certificate)')
    axes[0].set(ylabel='Scan receive -> prediction (ms)', title='Same policy and cap6: recorded control latency changed')
    z=now['z']; pr=z['_agent_prediction'];c=z['core'];m=now['motion'];origin=now['start']
    axes[1].plot(pr[:,0]-origin, pr[:,1], color='#b63d33', label='Published steering')
    axes[1].axhline(.48, color='gray', ls=':');axes[1].axhline(-.48, color='gray', ls=':')
    axes[1].set(ylabel='Steering command (rad)')
    axes[2].plot(pr[:,0]-origin, pr[:,2], label='Speed command', color='#2674a5')
    axes[2].plot(c[:,0]-origin, c[:,8]/3350, label='ERPM/3350 (wheel-speed proxy)', color='#c98327')
    k=(m[:,5]<.04)&(m[:,7]<40)
    axes[2].plot(m[k,0]-origin,m[k,8],'.',ms=2,label='Local scan-motion estimate',color='#30996c')
    axes[2].set(ylabel='Speed (m/s)')
    axes[3].plot(z['t']-origin, now['front'], label='Front +/-10deg distance p10', color='#2674a5')
    axes[3].axhline(.3,ls='--',color='gray');axes[3].set(ylabel='Front range (m)', ylim=(0,6))
    twin=axes[3].twinx();twin.plot(z['t']-origin,now['invalid_front']*100,color='#b8860b',alpha=.6,label='Out-of-range beams in front90')
    twin.set(ylabel='Out-of-range beams (%)', ylim=(0,100));twin.legend(loc='upper right',fontsize=8)
    axes[4].plot(c[:,0]-origin,c[:,3],label='Motor current',color='#834fad');axes[4].set(ylabel='Motor current (A)',xlabel='Seconds since first prediction')
    for ax in axes:
        ax.set_xlim(-.3,23.5);ax.grid(alpha=.25);ax.legend(loc='upper left',fontsize=8)
        for a,b in now['report']['front_10deg_p10_below_0p3m_intervals_bag_s']:
            ax.axvspan(a-origin,b-origin,color='#b63d33',alpha=.10)
    fig.suptitle('Near-wall shaded periods are range markers, not independently measured impacts',fontsize=12)
    fig.savefig(path,dpi=140);plt.close(fig)


def main():
    now, old = [load(n) for n in NAMES]
    report = dict(date='2026-12-11', comparison_settings=settings_comparison(),
        failed=now['report'], reference=old['report'],
        conclusion='Large observed perception-to-command delay is the clearest measured difference. LiDAR hardware failure is not established.',
        user_observation='Same qualifying topology, small wall changes. Earlier contact during wobble, then stopped against a corner before the long straight. Mount change unknown, considered unlikely by user.',
        limitations=[
            'Bag receive timestamps do not instrument callback entry, CUDA kernels, servo or physical impact time.',
            'Other CPU/GPU load, power/clock/temperature and DDS scheduling were not recorded; exact runtime bottleneck remains unresolved.',
            'Overrange 65.533m samples exist in both recordings and become30m in the deployed preprocessing. More front-sector gaps in this trajectory do not alone prove sensor failure.',
            'Scan registration rejects missing returns and uses an ERPM prior; coherent retained points cannot validate every beam.',
            'Post-contact wheel-speed proxy is not actual vehicle ground speed.',
            'The reference and failed run follow different physical trajectories. No controlled latency intervention has been performed.',
            'No policy weights, runtime, calibration or deployment settings were changed during this analysis.'])
    report['precontact_latency_distance_example'] = dict(speed_mps=4.,
        failed_m=float(4*now['report']['scan_receive_to_command']['_agent_prediction']['seconds']['median']),
        reference_m=float(4*old['report']['scan_receive_to_command']['_agent_prediction']['seconds']['median']),
        note='Distance traveled in the measured median delay at an illustrative constant4m/s, not measured collision distance.')
    dest=ROOT/'reports/model24_exit_collision_20261211.json'
    dest.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    image=ROOT/'reports/figures/model24_exit_collision_20261211.png'
    plots(now,old,image)
    np.savez_compressed(ROOT.parent/(NAMES[0]+'_analysis')/'diagnostic_curves.npz',
        t=now['z']['t'],front=now['front'],front_invalid_fraction=now['invalid_front'],
        prediction=now['z']['_agent_prediction'],prediction_latency_s=now['age'])
    print(json.dumps(dict(report=str(dest),figure=str(image),settings=report['comparison_settings'],
        failed_latency=report['failed']['scan_receive_to_command'],
        reference_latency=report['reference']['scan_receive_to_command'],
        failed_proximity=report['failed']['front_10deg_p10_below_0p3m_intervals_bag_s'],
        failed_response=report['failed']['exploratory_scan_motion_fit'],
        reference_response=report['reference']['exploratory_scan_motion_fit'],
        failed_post=report['failed']['post_proximity']),indent=2))


if __name__ == '__main__':
    main()
