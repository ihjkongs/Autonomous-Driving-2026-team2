#!/usr/bin/env python3
"""Compare a new K9 bag to the teammate baselines; no vehicle commands."""
import argparse
import json
from pathlib import Path
import sys

import yaml

from audit_bag import audit
from k9_profile import TRIAL, POLICY_SHA, CALIBRATION


def compare(report, settings):
    references = [json.loads((TRIAL/'reports'/n).read_text()) for n in ('reference_1939.json', 'reference_1943.json')]
    checks = dict(recorded_input_output_matches=(
        report['replay_error_steering_rad']['maximum'] <= .0005 and
        report['replay_error_speed_mps']['maximum'] <= .0005),
        no_recorded_vesc_faults=set(report['vesc_fault_counts']) == {'0'})
    params = None
    if settings is not None:
        cfg = yaml.safe_load((settings/'agent_node.actual.yaml').read_text())
        params = next(v['ros__parameters'] for k, v in cfg.items() if k.strip('/') == 'agent_node')
        runtime = json.loads((settings/'runtime.json').read_text())
        checks['policy_identity_matches'] = runtime.get('policy_sha256') == POLICY_SHA
        checks['reference_node_combination_matches'] = all(params.get(k) == v for k, v in dict(
            speed_limit=8., max_acceleration=4., max_deceleration=7., enable_speed_limiter=True,
            left_turn_assist=False, response_compensation_file='', laser_yaw_offset=0.,
            dry_run=False, keyboard_control=True).items())
        checks['reference_steering_pipeline_matches'] = params.get('steering_smoothing_mode', 'off') == 'off'
        vesc = yaml.safe_load((settings/'vesc.yaml').read_text())['/**']['ros__parameters']
        checks['calibration_matches'] = all(vesc.get(k) == v for k, v in CALIBRATION.items())
    return dict(checks=checks, parameters=params,
        metrics={key: dict(current=report[key], reference_1939=references[0][key], reference_1943=references[1][key])
                 for key in ('scan_receive_hz', 'scan_receive_to_prediction_receive_ms', 'prediction_speed',
                             'positive_drive_speed', 'wheel_speed_erpm3350_mps', 'motor_current_a',
                             'raw_range_min_m', 'scans_rejected_by_current_preprocessing')},
        physical_equivalence='UNDETERMINED: same-input model parity is distinct from a matched physical trajectory/lap test.',
        lap_and_segment_comparison='After transfer, use the same 8 section gates and lap line in reference/qual_sections.json. No lap time is inferred from total bag duration or integrated wheel distance here.',
        reference_clean_laps=dict(ids=[1,2,3,4,5,6,7,8,9,10,12], median_s=15.502, minimum_s=15.411, maximum_s=15.623,
            excluded='Lap11 crosses an unrecorded interval; lap13 has obstacle contact and is not in the clean bag.'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bag', type=Path, required=True)
    p.add_argument('--settings', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    settings = a.settings or Path(str(a.bag).rstrip('/')+'_settings')
    if not settings.is_dir(): raise SystemExit('Matching settings folder is required: '+str(settings))
    report, _ = audit(a.bag)
    result = compare(report, settings)
    a.output.mkdir(parents=True, exist_ok=True)
    (a.output/'current_bag_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    (a.output/'comparison.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    lines = ['# K9 실차 비교', '', '같은 라이다 입력의 출력 재현과 실차 성능 비교는 구분한다.', '', '| 검사 | 결과 |', '|---|---|']
    lines += ['| %s | %s |' % (k, v) for k, v in result['checks'].items()]
    lines += ['', '팀원 기준: 같은 예선 맵, 8/4/7, limiter on, ERPM/3350. 관측 가능한 clean 완주 11랩 중앙값 15.502초.',
              '', '속도·지연 상세는 comparison.json. 위치/구간·랩 비교는 같은 게이트로 별도 확인하며, 이 도구는 무충돌이나 궤적 일치를 자동 인증하지 않는다.']
    (a.output/'comparison.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(result['checks'], indent=2)); print('Comparison:', a.output)


if __name__ == '__main__': main()
