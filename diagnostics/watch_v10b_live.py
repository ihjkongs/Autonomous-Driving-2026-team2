#!/usr/bin/env python3
"""Observe existing ROS status/candidate messages without running a policy."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import time


def statistics(values):
    values = sorted(float(v) for v in values if math.isfinite(float(v)))
    if not values:
        return None

    def percentile(q):
        index = (len(values)-1)*q
        lower = int(index)
        upper = min(lower+1, len(values)-1)
        return values[lower]+(values[upper]-values[lower])*(index-lower)

    return dict(samples=len(values), median=percentile(.5), p95=percentile(.95),
                maximum=values[-1], mean=sum(values)/len(values))


def report(rows, statuses, elapsed, budget_ms=25.):
    valid = [r for r in rows if r['packet'].get('valid') is True]
    times = [r['packet']['compute_ms'] for r in valid]
    modes = sorted(set(str(r['packet'].get('mode', 'unknown')) for r in valid))
    localization = [r['packet']['localization_ms'] for r in valid
                    if 'localization_ms' in r['packet']]
    latest = statuses[-1] if statuses else None
    return dict(
        diagnostic_only=True, inference_performed=False, motor_commands_sent=False,
        observed_seconds=elapsed, candidate_messages=len(rows), valid_candidates=len(valid),
        policy_compute_ms=statistics(times), last_120_valid_compute_ms=statistics(times[-120:]),
        frames_over_25ms=sum(t > budget_ms for t in times),
        localization_ms=statistics(localization),
        background_localizer_compute_ms={name: statistics([
            r['packet']['compute_ms'] for r in valid
            if r['packet'].get('localization_'+name+'_active') is True])
            for name in ('twin', 'challenger')},
        input_stamp_to_listener_ms=statistics([r['input_age_ms'] for r in rows
                                               if r['input_age_ms'] is not None]),
        candidate_listener_interarrival_ms=statistics([
            1000*(b['received_s']-a['received_s']) for a, b in zip(rows, rows[1:])]),
        by_localization_mode={mode: dict(
            compute_ms=statistics([r['packet']['compute_ms'] for r in valid
                                    if str(r['packet'].get('mode', 'unknown')) == mode]),
            quality=statistics([r['packet']['quality'] for r in valid
                                if str(r['packet'].get('mode', 'unknown')) == mode]))
            for mode in modes},
        invalid_candidate_errors=dict(Counter(str(r['packet'].get('error', 'unspecified'))
                                              for r in rows if r['packet'].get('valid') is not True)),
        guard_readiness_counts=dict(Counter(s.get('readiness_reason', 'unknown') for s in statuses)),
        latest_guard_status=latest,
        slowest_candidates=sorted(valid, key=lambda r: r['packet']['compute_ms'], reverse=True)[:10],
        scope='Read existing messages only. Compute time is reported by the running policy, not remeasured here.',
        limitations=[
            'Listener intervals and source-stamp age also include ROS transport and listener scheduling.',
            'Mode-specific timing can identify an association, not a cause of a slow frame.',
            'Existing candidate messages do not separate localization and neural component times.',
            'Diagnostic statistics never create a preflight receipt or authorize vehicle commands.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=float, default=15.)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or not 3. <= args.seconds <= 180.:
        parser.error('--seconds must be between3 and180')
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String

    rclpy.init()
    node = Node('external_trial_live_timing_observer')
    rows, statuses, malformed = [], [], Counter()

    def candidate(message):
        try:
            packet = json.loads(message.data)
            if not isinstance(packet, dict):
                raise ValueError('not an object')
            if packet.get('valid') is True:
                for key in ('compute_ms', 'quality'):
                    value = packet[key]
                    if type(value) not in (float, int) or not math.isfinite(value):
                        raise ValueError('invalid '+key)
            age = packet.get('input_stamp')
            age = ((node.get_clock().now().nanoseconds/1e9-float(age))*1000.
                   if age is not None else None)
            if age is not None and not math.isfinite(age):
                raise ValueError('invalid input stamp')
            rows.append(dict(received_s=time.monotonic(), input_age_ms=age, packet=packet))
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            malformed['candidate: '+str(exc)] += 1

    def status(message):
        try:
            packet = json.loads(message.data)
            if not isinstance(packet, dict):
                raise ValueError('not an object')
            statuses.append(packet)
        except (TypeError, ValueError) as exc:
            malformed['status: '+str(exc)] += 1

    subscriptions = [
        node.create_subscription(String, '/external_trial/candidate', candidate, 10),
        node.create_subscription(String, '/external_trial/status', status, 10)]
    began = time.monotonic()
    print('Observing existing messages for %.0fs; no policy calls or motor commands.' % args.seconds, flush=True)
    try:
        while rclpy.ok() and time.monotonic()-began < args.seconds:
            rclpy.spin_once(node, timeout_sec=.1)
    except KeyboardInterrupt:
        pass
    finally:
        elapsed = time.monotonic()-began
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
    result = report(rows, statuses, elapsed)
    result['malformed_messages'] = dict(malformed)
    output = args.output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    compact = {k: v for k, v in result.items() if k not in ('slowest_candidates', 'limitations')}
    print(json.dumps(compact, indent=2, allow_nan=False), flush=True)
    print('Report:', output, flush=True)
    if not rows or not statuses:
        raise SystemExit('Missing candidate/status messages; confirm the launch and ROS domain before interpreting this report.')


if __name__ == '__main__':
    main()
