"""Summarize verified lab results and publish only research documentation."""
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
from statistics import mean
import subprocess
import time

import numpy as np

from recovery.supervise import BASES, BRANCH, PROJECT, ROOT, WORK, policy, stamp
from common import sha


def rows_for(name, split='dev'):
    directory = WORK/name/f'evaluation_{split}'
    summary = json.loads((directory/'summary.json').read_text())
    rows = [json.loads(Path(path).read_text()) for path in summary['results']]
    if len(rows) != summary['planned'] or len(rows) != summary['measured']:
        raise ValueError(f'Incomplete evaluation {name}')
    if (len({r['id'] for r in rows}) != len(rows) or not rows
            or any(r['policy_sha256'] != summary['policy_sha256'] for r in rows)
            or sha(Path(summary['policy'])) != summary['policy_sha256']):
        raise ValueError(f'Inconsistent or modified evaluation artifact: {name}')
    return rows


def score(name, split='dev'):
    rows = rows_for(name, split)
    laps = {row['requested_laps'] for row in rows}
    if laps != {5} or any(row['intervention_frames'] or not row['student_controlled'] for row in rows):
        raise ValueError(f'Not an unassisted five-lap evaluation: {name}')
    groups = {}
    all_done = []
    for scenario in ('normal', 'recovery'):
        cases = [r for r in rows if r['scenario'] == scenario]
        done = [r for r in cases if r['outcome'] == 'complete' and r['laps_done'] >= 5]
        all_done.extend(done)
        groups[scenario] = dict(done=len(done), total=len(cases),
                                mean=mean(r['seconds'] for r in done) if done else None,
                                min_clearance=min((r['minimum_clearance_m'] for r in done), default=None),
                                worst_clearance=min((r['minimum_clearance_m'] for r in cases), default=None))
    failed = [r for r in rows if r not in all_done]
    cap_groups = {(r['map'], r['branch'], r['scenario']): set() for r in rows}
    for r in rows:
        cap_groups[(r['map'], r['branch'], r['scenario'])].add(r['cap'])
    paired = all(caps == {6., 8.} for caps in cap_groups.values())
    return dict(name=name, split=split, path=rows[0]['policy'], sha256=rows[0]['policy_sha256'],
                map_assets_sha256=rows[0]['map_assets_sha256'], groups=groups,
                complete=len(all_done), total=len(rows), paired=paired,
                failures=[dict(id=r['id'], outcome=r['outcome'], seconds=r['seconds'],
                    minimum_clearance_m=r['minimum_clearance_m'], cap=r['cap']) for r in failed],
                mean=mean(r['seconds'] for r in all_done) if all_done else None)


def rank(s):
    return (s['complete']/s['total'], -(s['mean'] if s['mean'] is not None else float('inf')))


def speed_peaks(name, split='dev', scenario=None):
    peaks = [0., 0., 0.]
    for row in rows_for(name, split):
        if scenario is not None and row['scenario'] != scenario:
            continue
        with np.load(row['trace']) as z:
            if 'control' not in z:
                continue
            for i, value in enumerate((z['control'][:, 2], z['trace'][:, 6], z['trace'][:, 4])):
                peaks[i] = max(peaks[i], float(np.max(value, initial=0.)))
    return peaks


def cap_effect(name, split):
    cap_frames = 0
    pairs = collections.defaultdict(dict)
    for row in rows_for(name, split):
        with np.load(row['trace']) as z:
            if 'control' in z:
                c = z['control']
                cap_frames += int(np.count_nonzero(c[:,2] > c[:,3]+1.e-6))
            pairs[(row['map'], row['branch'], row['scenario'])][row['cap']] = z['trace'][:,4].copy()
    matched = [p for p in pairs.values() if {6., 8.} <= p.keys()]
    return cap_frames, sum(np.array_equal(p[6.],p[8.]) for p in matched), len(matched)


def write_lap_times(research, trials):
    out = research.root/'lap_times.csv'
    tmp = out.with_suffix('.tmp')
    with tmp.open('w', newline='') as fh:
        writer = csv.writer(fh)
        writer.writerow(['trial','split','scenario','map','branch','cap_mps','lap','seconds',
                         'first_lap_after_rejoin','outcome','run_minimum_clearance_m'])
        for trial in trials:
            for row in rows_for(trial['name'], trial['split']):
                if not row.get('rejoined_at_s') and row['scenario'] != 'normal':
                    continue
                trace = Path(row['trace'])
                if row.get('alternate_layout'):
                    map_root = trace.parents[1]/'alternate_maps'
                elif row.get('stress_profile') == 'walls':
                    map_root = trace.parents[1]/'wall_maps'
                else:
                    map_root = WORK/'maps'
                name = row['map']
                center = np.loadtxt(map_root/name/(name+'_centerline.csv'),delimiter=',')[:,:2]
                length = np.linalg.norm(np.diff(np.r_[center,center[:1]],axis=0),axis=1).sum()
                with np.load(trace) as f:
                    frames = f['trace']
                previous = float(row.get('rejoined_at_s') or 0.)
                for lap in range(1, 6):
                    crossing = np.flatnonzero(frames[:,10] >= lap*length-1e-5)
                    if not len(crossing):
                        break
                    end = (int(crossing[0])+1)*.025
                    writer.writerow([trial['name'],trial['split'],row['scenario'],name,row['branch'],row['cap'],
                                     lap,round(end-previous,3),int(lap==1 and row['scenario']=='recovery'),
                                     row['outcome'],row['minimum_clearance_m']])
                    previous = end
    tmp.replace(out)


def data_digest(name):
    p = WORK/name/'collection/summary.json'
    s = json.loads(p.read_text())
    pairs = []
    for path in s['results']:
        r = json.loads(Path(path).read_text())
        if r.get('dataset_sha256'):
            pairs.append((Path(r['dataset']).name, r['dataset_sha256']))
    return hashlib.sha256(json.dumps(sorted(pairs), separators=(',', ':')).encode()).hexdigest()


def region(path, key, lines):
    text = path.read_text()
    begin, end = f'<!-- {key}:begin -->', f'<!-- {key}:end -->'
    replacement = begin+'\n'+'\n'.join(lines)+'\n'+end
    if begin in text and end in text:
        before, tail = text.split(begin, 1)
        text = before+replacement+tail.split(end, 1)[1]
    else:
        text = text.rstrip()+'\n\n'+replacement+'\n'
    temp = path.with_suffix('.md.provisional')
    temp.write_text(text)
    temp.replace(path)


def display(val):
    return f'{val:.3f}' if val is not None else '—'


def report(research, final=True):
    outcomes = []
    for r in research.records:
        if not r['valid'] or r['action'] != 'evaluate':
            continue
        split = 'test' if 'evaluation_test' in r['result'] else 'dev'
        try:
            outcomes.append(score(r['name'], split))
        except (ValueError, OSError, KeyError):
            continue
    fixed = [s for s in outcomes if s['split']=='dev' and s['paired'] and s['total']==42
             and not any(token in s['name'] for token in ('_stress', '_wall', '_alternate'))]
    fixed.sort(key=rank, reverse=True)
    best = fixed[0] if fixed else None
    research.best = best
    state = [
        f'## {research.name} 연구실 자동 연구',
        '',
        f'{stamp()} 기준. 시작 {stamp(research.started)}, 실험 중단 {stamp(research.work_end)}, 절대 종료 {stamp(research.deadline)}.',
        f'상태 {research.state}. {research.halt_reason or "실험 진행 중"}.',
        f'실행기 PID {os.getpid()}, 로그와 STATUS 폴더 `{research.root.relative_to(PROJECT)}`.',
    ]
    if best:
        n, r = best['groups']['normal'], best['groups']['recovery']
        state += [f'고정 dev 최상위 `{best["name"]}`. 정상 {n["done"]}/{n["total"]}, 복구 {r["done"]}/{r["total"]}.',
                  f'정책 `{best["path"]}`, SHA256 `{best["sha256"]}`.']
    if research.test_policy:
        state += [f'한 번만 사용하도록 고정한 최종 시험 정책 `{research.test_policy["sha256"]}`.']
    else:
        state += ['최종 시험 평가 실행 기록은 없다.']
    state += ['정적 단독주행·후진 응답은 시뮬레이터 조건이다. 실차 배포와 뒤쪽 교통의 안전성은 미검증이다.']

    detail = [f'## {research.name} 자동 연구 기록', '',
        f'작성 {stamp()}. 인계 코드 `{research.initial_commit}`. 시작 {stamp(research.started)}, 절대 종료 {stamp(research.deadline)}.',
        f'기준 정책 SHA256 0.80 `{research.baselines["0.80"]}`, 0.85 `{research.baselines["0.85"]}`, 0.90 `{research.baselines["0.90"]}`.',
        '정상 5랩 기준 평균은 각각 127.430초, 118.320초, 110.455초다. 0.80 기존 복구 5랩은 11/16이다.',
        '동일한 시작마다 6/8m/s 상한을 시험했으며 기본 전진 가속 4, 감속 7, 후진 가속 0.6m/s² 및 정지 후 방향 전환 조건을 사용했다.',
        '선택은 고정 dev 성공률을 우선하고 동일 성공률에서 완료 시간 평균을 비교한다. 복구 시간은 출발과 정지·후진·정상 경로 복귀를 포함한다.',
        '', '| 실행 | 정상 성공 | 정상 평균 초 / 최소 여유 m | 복구 성공 | 복구 평균 초 / 최소 여유 m | 정상 요청 / 제한 후 / 실제 최고 m/s | 상한 작동 프레임 / 같은 실제 속도 쌍 |',
        '| --- | --- | --- | --- | --- | --- | --- |']
    for s in outcomes:
        n, r = s['groups']['normal'], s['groups']['recovery']
        peaks = ' / '.join(display(x) for x in speed_peaks(s['name'], s['split'], 'normal'))
        cut, same, total_pairs = cap_effect(s['name'], s['split'])
        detail.append(f'| `{s["name"]}` | {n["done"]}/{n["total"]} | {display(n["mean"])} / {display(n["min_clearance"])} | '
                      f'{r["done"]}/{r["total"]} | {display(r["mean"])} / {display(r["min_clearance"])} | {peaks} | '
                      f'{cut} / {same}/{total_pairs} |')
    if best:
        detail.extend(['', f'고정 dev 최상위 모델 `{best["path"]}`의 SHA256은 `{best["sha256"]}`.',
            f'기준 지도·정상 경로·분기 버전 SHA256 `{best["map_assets_sha256"]}`.'])
        if best['failures']:
            detail.append('고정 dev에서 남은 실패는 '+', '.join(f'{f["id"]} {f["outcome"]} {f["seconds"]:.3f}초'
                                                               for f in best['failures'])+'다.')
    if final:
        intact = all(sha(policy(v)) == research.baselines[k] for k, v in BASES.items())
        detail.append(f'기준 0.80·0.85·0.90 해시 재검증 결과 {"일치" if intact else "불일치"}.')
        write_lap_times(research, outcomes)
        detail.append(f'개별 랩 시간은 `{research.root.relative_to(PROJECT)}/lap_times.csv`에 보존했다.')
    detail.extend(['', '단계별 argv·코드 커밋·시각·산출물·측정치는 연구 폴더 `stages.jsonl`에 있다.',
                   '실차 후진 보정·후방 교통 안전·Jetson 배포는 이 실행에서 검증하지 않았다.'])
    for r in research.records:
        if r['action'] == 'collect' and r['valid']:
            detail.append(f'- train 자료 `{r["name"]}` {r["findings"].get("outcomes")} SHA256 `{data_digest(r["name"])}`.')
        elif not r['valid']:
            detail.append(f'- 미완료 단계 `{r["name"]}` 종료 코드 {r["exit"]}, 로그 `{r["log"]}`.')
    if research.test_policy is None:
        detail.append('최종 선택 조건을 충족하지 못했거나 실험 기간이 끝나 test 지도를 보존했다.' if final
                      else '다음 강건성 및 복구 검증을 진행 중이다. 최종 시험 평가는 선택 후에 수행한다.')
    else:
        detail.append(f'최종 시험 선택 기록 `{research.root.relative_to(PROJECT)}/SELECTION.json`. 결과를 학습이나 재선택에 사용하지 않는다.')
    advanced = research.root/'advanced.json'
    if advanced.exists():
        detail += ['', advanced.read_text()]
    region(ROOT/'CURRENT_STATE.md', research.name, state)
    region(ROOT/'EXPERIMENT_LOG.md', research.name, detail)
    (research.root/'REPORT.md').write_text('\n'.join(detail)+'\n')
    if final:
        publish(research)


def publish(research):
    if time.time() >= research.deadline-5:
        return
    branch = subprocess.check_output(['git','branch','--show-current'], cwd=PROJECT, text=True).strip()
    if branch != BRANCH:
        print('Skipped Git publishing on changed branch', branch, flush=True)
        return
    paths = ['final_training/CURRENT_STATE.md', 'final_training/EXPERIMENT_LOG.md']
    command = ['git', '-c', 'user.name=Codex Lab WSL', '-c', 'user.email=codex@users.noreply.github.com',
               'commit', '--only', '-m', f'Record {research.name} research results', '--', *paths]
    subprocess.run(command, cwd=PROJECT, timeout=30, check=False)
    helper = '/mnt/c/Program Files/Git/mingw64/bin/git-credential-manager.exe'
    args = ['git']
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')
    if Path(helper).is_file():
        args.extend(['-c', f'credential.helper=!"{helper}"', '-c', 'credential.interactive=never'])
        env['WSLENV'] = (env.get('WSLENV','')+':GCM_INTERACTIVE').lstrip(':')
    for _ in range(2):
        remain = int(research.deadline-time.time())
        if remain < 10:
            break
        result = subprocess.run([*args, 'push', 'origin', 'HEAD:refs/heads/'+BRANCH], cwd=PROJECT, env=env,
                                timeout=min(40, remain-5), check=False)
        if result.returncode == 0:
            return
        time.sleep(3)
    print('Git push incomplete; the local research commit and logs are retained.', flush=True)
