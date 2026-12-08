"""Export every frozen Model25 trial, limitations and a self-contained map report."""
import base64
from datetime import datetime, timezone, timedelta
import hashlib
import html
import io
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'reports/data/model25_development_20261208'
OUT = ROOT/'docs/model25_map_segment'
MODEL = ROOT/'src/f1tenth/results/imitation/25_map_segment_hybrid_model24_1080_270_8mps_4frames'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    trials = []
    for group in ['final_current', 'final_uncertainty', 'final_shadow']:
        for path in sorted((DATA/group).glob('*.json')):
            data = json.loads(path.read_text())
            if data['implementation_sha256'] != digest(ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py'):
                raise ValueError('Frozen implementation differs from trial '+str(path))
            row = {k:v for k,v in data.items() if k not in ('diagnostics', 'trace')}
            row['source'] = str(path.relative_to(ROOT))
            row['mean_lap_time_s'] = data['elapsed_s']/10. if data['outcome'] == 'complete' else None
            trials.append(row)
    if len(trials) != 20:
        raise ValueError('Expected all 20 predeclared trials, found %d' % len(trials))
    replay = json.loads((DATA/'final_real/summary.json').read_text())
    preflight = json.loads((ROOT/'reports/model25_preflight_20261208.json').read_text())
    suites = ET.parse(ROOT/'reports/model25_software_tests_20261208.xml').getroot()
    tests = dict(tests=sum(int(s.attrib.get('tests', 0)) for s in suites),
                 failures=sum(int(s.attrib.get('failures', 0)) for s in suites),
                 errors=sum(int(s.attrib.get('errors', 0)) for s in suites))
    groups = []
    for mode, world in [('active', 'current'), ('active', 'old'), ('active', 'current_stress'), ('shadow', 'current')]:
        for cap in [6., 8.]:
            selected = [r for r in trials if r['execution_mode']==mode and r['world']==world and r['cap']==cap]
            passed = [r for r in selected if r['outcome']=='complete']
            groups.append(dict(mode=mode, world=world, cap=cap, trials=len(selected), complete=len(passed),
                mean_lap_time_s=float(np.mean([r['mean_lap_time_s'] for r in passed])) if passed else None,
                minimum_body_clearance_m=min(r['minimum_body_clearance_40hz_m'] for r in selected),
                mean_lap_time_scope='completed runs only; stopped runs are listed separately, not assigned a lap time'))
    failures = [r for r in trials if r['outcome']!='complete']
    report = dict(created_kst=datetime.now(timezone(timedelta(hours=9))).isoformat(), model_number=25,
        type='Known-map segment controller with frozen Model24 straight35 neural parent; no new neural training',
        implementation_sha256=digest(ROOT/'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/mapped_route.py'),
        groups=groups, trials=trials, failures=failures, real_recording_replay=replay,
        software_tests=tests, preflight=preflight, active_drive_qualified=False,
        release_block_reasons=[
            'One of four current-response cap8 runs stopped after localization failure before completing ten laps.',
            'The causal replay and the offline estimate disagree by >1m in part of the real recording. Neither is independent position ground truth.',
            'Jetson ROS build, live timing and Model25 physical closed-loop operation have not been checked.'],
        scope=[
            'Every simulation run targets ten continuous laps; random manual-initialization errors and response uncertainty are recorded per trial.',
            'Simulation uses a virtual ERPM speed sensor, not simulator x/y/yaw feedback. Complete trials use full body raster clearance at40Hz.',
            'Lap average is total elapsed simulation time/10, including initial stationary localization and startup acceleration.',
            'Real replay is a causal one-pass calculation on unchanged recorded observations; candidate commands did not move the recorded car.',
            'No new wall-geometry perturbation suite is included; the small sample is not a general collision-free guarantee.',
            'The shadow comparison executes the original parent actions; mode counts there describe unexecuted candidate modes.'])
    report_path = ROOT/'reports/model25_map_segment_validation_20261208.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    manifest_path = MODEL/'deployment.json'; manifest = json.loads(manifest_path.read_text())
    manifest.update(active_drive_qualified=False, status='shadow_prototype_pending_localization_qualification',
                    validation_report_sha256=digest(report_path), release_block_reasons=report['release_block_reasons'])
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')

    # Embed all necessary assets; file:// opening works without a web server.
    buffer = io.BytesIO(); Image.open(ROOT/'maps/qualifying_20261201/map.pgm').save(buffer, format='PNG')
    map_url = 'data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode()
    route = np.loadtxt(ROOT/'src/f1tenth/installation/maps/Qualifying_20261201/Qualifying_20261201_centerline.csv', delimiter=',')[:, :2]
    ss = np.r_[0., np.cumsum(np.linalg.norm(np.diff(route, axis=0), axis=1))]
    history = json.loads((DATA/'final_real/trajectory.json').read_text())
    source = ROOT.parent/(replay['source_bag']+'_analysis')
    reference = np.genfromtxt(source/'localized_trajectory.csv', delimiter=',', names=True)
    reference_by_index = {int(row['scan_index']):row for row in reference}
    z = np.load(source/'extracted.npz'); scans = z['ranges']
    extraction = json.loads((source/'extraction.json').read_text())
    meta = extraction['scan_metadata']; ids = np.arange(0, scans.shape[1], 12)
    angles = meta['angle_min']+ids*meta['angle_increment']
    frames = []
    for row in history[::2]:
        loc = row['localization']; ref = reference_by_index.get(row['scan_index'])
        if loc.get('pose') is None or ref is None: continue
        ranges = scans[row['scan_index']][ids]
        good = np.isfinite(ranges)&(ranges>.12)&(ranges<12.)
        points = np.c_[ranges[good]*np.cos(angles[good])+.13, ranges[good]*np.sin(angles[good])]
        frames.append(dict(t=round(row['t'], 3), p=np.round(loc['pose'], 4).tolist(), valid=loc['valid'],
            reference=[float(ref[k]) for k in ['base_x_m','base_y_m','yaw_rad']],
            points=np.round(points, 3).tolist(), mode=row['control']['mode'],
            nominal=np.round(row['actual_command'], 3).tolist(), candidate=np.round(row['candidate'], 3).tolist()))
    sim_paths = []
    for path in [DATA/'final_current/current_cap8_408610.json', DATA/'final_current/current_cap8_408613.json']:
        d = json.loads(path.read_text())
        estimates = [[r['t'], *r['localization']['pose'], r['localization']['valid']]
                     for r in d['diagnostics'] if r['localization'].get('pose') is not None]
        sim_paths.append(dict(seed=d['seed'], outcome=d['outcome'], trace=d['trace'], estimates=estimates))
    payload = json.dumps(dict(map=map_url, origin=[-3.275, -6.675], resolution=.05, width=465, height=193,
        route=route.round(3).tolist(), straight=route[ss<=16.].round(3).tolist(), frames=frames,
        sim_paths=sim_paths), ensure_ascii=False, separators=(',', ':'))
    table = ''
    names = {'current':'최신 응답','old':'이전 응답','current_stress':'응답 변동'}
    for g in groups:
        table += '<tr><td>%s</td><td>%s</td><td>%.0f</td><td>%d / %d</td><td>%.3f초</td><td>%.1fcm</td></tr>' % (
            '지도 제어' if g['mode']=='active' else '부모 모델(shadow)', names[g['world']], g['cap'],
            g['complete'], g['trials'], g['mean_lap_time_s'], 100*g['minimum_body_clearance_m'])
    source_html = (ROOT/'tools/templates/model25_report.html').read_text()
    replacements = dict(__PAYLOAD__=payload, __RESULTS__=table,
        __TRACKING__='%.1f' % (100*replay['valid_fraction']),
        __DISCREPANCY__='%.2f' % replay['comparison_to_offline_estimate_not_ground_truth']['position_p95_m'],
        __TESTS__=str(tests['tests']))
    for key, value in replacements.items(): source_html = source_html.replace(key, value)
    (OUT/'index.html').write_text(source_html)
    print(json.dumps(dict(report=str(report_path), html=str(OUT/'index.html'), tests=tests,
                          groups=groups, failures=len(failures)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
