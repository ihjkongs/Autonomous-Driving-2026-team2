"""Selection on dev, bounded DAgger iterations, and a sealed one-shot test stage."""
import json
from pathlib import Path
import time

from common import atomic_json, sha
from recovery.research_report import data_digest, rank, report, rows_for, score
from recovery.supervise import BASES, WORK, policy, stamp

TRAIN = ['lab_expert_01', 'lab_train_aug_02', 'lab_train_guided_02', 'lab_train_offset_guided_06']
INITIALIZATION = WORK/'lab_fit_feedback_03/candidate/checkpoint.pt'
ANCHOR = policy(BASES['0.80'])
PROFILES = (
    ('steering', .19, .025),
    ('clearance', .19, .025),
    ('clearance', .00, .025),
    ('transition', .19, .025),
    ('clearance', .14, .045),
    ('clearance', .24, .020),
    ('transition', .14, .045),
)


def collections(names):
    return [token for name in names for token in ('--collection', name)]


def quick_result(name):
    rows = rows_for(name)
    groups = {scenario: [row for row in rows if row['scenario']==scenario]
              for scenario in ('normal','recovery')}
    good = {}
    for scenario, cases in groups.items():
        goal = 'complete' if scenario=='normal' else 'recovered'
        good[scenario] = sum(row['outcome']==goal and row['intervention_frames']==0
                             and row['student_controlled'] for row in cases)
    return good['normal'], good['recovery']


def package(research, label, model, mode, pace=.80, floor=.19, stop=.025):
    name, _ = research.stage(label, 'pace', '--policy', ANCHOR, '--forward-scale', pace,
                             '--adaptation-policy', model, '--adaptation-mode', mode,
                             '--reverse-crawl', floor, '--clearance-stop', stop, limit=90)
    return policy(name) if name else None


def acquire(research, number, source, *, offset):
    args = ['--split','train','--maps-per-split',20,'--branches-per-map',5,'--seconds',65,
            '--augmented','--collection-seed',70000+number*1000,'--policy',source]
    if offset:
        args += ['--offset-recovery-starts']
    else:
        args += ['--include-normal']
    if number % 3 == 2:
        args += ['--clearance-labels']
    name, result = research.stage(f'r{number:02d}_dagger', 'collect', *args, limit=450)
    if name:
        print(stamp(), 'train dataset', name, data_digest(name), result['outcomes'], flush=True)
    return name


def evaluate_full(research, label, artifact, results):
    name, _ = research.evaluate(label, artifact, laps=5, limit=660)
    if not name:
        return None
    s = score(name)
    results.append(s)
    research.best = max(results, key=rank)
    research.status()
    return s


def stress(research, label, artifact, profile, seed):
    name, _ = research.stage(label, 'evaluate', '--split','dev','--maps-per-split',5,
        '--branches-per-map',5,'--include-normal','--laps',5,'--seconds',300,
        '--evaluate-cap',6,'--evaluate-cap',8,'--policy',artifact,'--trace-controls',
        '--stress-profile',profile,'--stress-seed',seed, limit=660)
    return score(name) if name else None


def robust_pass(research, result, number):
    """Keep a candidate eligible only after independent perturbed runs."""
    checks = []
    for i, profile in enumerate(('pose_sensor','vehicle','walls')):
        if research.work_end-time.time() < 720:
            return False, checks
        trial = stress(research, f'r{number:02d}_stress{i}', result['path'], profile, 88000+number*10+i)
        if trial is None:
            return False, checks
        checks.append(trial['name'])
        if trial['complete'] != trial['total'] or trial['total'] != 42:
            return False, checks
    return True, checks


def finish_selection(research, eligible):
    if not eligible or research.work_end-time.time() < 750:
        return
    chosen, checks = max(eligible, key=lambda item: rank(item[0]))
    selection = dict(selected_at=stamp(), policy=chosen['path'], sha256=sha(chosen['path']),
                     fixed_dev=chosen['name'], robustness_dev=checks,
                     rule='complete 42 fixed starts, complete all three robustness suites, then shortest dev mean')
    path = research.root/'SELECTION.json'
    if path.exists():
        raise RuntimeError('Selection already sealed')
    atomic_json(path, selection)
    research.test_policy = selection
    research.status()
    research.stage('final_test', 'evaluate', '--split','test','--maps-per-split',5,
                   '--branches-per-map',5,'--include-normal','--laps',5,'--seconds',300,
                   '--evaluate-cap',6,'--evaluate-cap',8,'--trace-controls','--policy',chosen['path'],
                   limit=660, expected='evaluation_test/summary.json')


def run_plan(research, initial, bases):
    fixed, eligible = [], []
    structural_trials = set()
    for name in bases.values():
        fixed.append(score(name))
    baseline_pending = True
    most_recent = [initial] if initial else []
    warm_checkpoint = INITIALIZATION
    last_progress = time.monotonic()
    for number in range(1, 31):
        research.check()
        if research.work_end-time.time() < 780:
            break
        if number > 1:
            stable = [v for v in fixed if v['complete']==42 and v['total']==42]
            if stable:
                from recovery.research_advanced import advanced_trial
                advanced = advanced_trial(research, max(stable, key=rank)['path'], number, structural_trials)
                if advanced and research.work_end-time.time() < 780:
                    break
            winner = max(fixed, key=rank)['path'] if fixed else ANCHOR
            extra = acquire(research, number, winner, offset=number % 3 != 0)
            if extra:
                most_recent.append(extra)
        # Keep source demonstrations and four recent DAgger distributions.
        used = TRAIN+most_recent[-4:]
        updates = (8500, 11000, 14000, 18000)[(number-1) % 4]
        if number % 3 == 1:
            warm_checkpoint = INITIALIZATION
        fit, _ = research.stage(f'r{number:02d}_fit', 'train', '--device','cuda:0',
            '--seed',60000+number,'--updates',updates,'--initialization',warm_checkpoint,
            '--focus-transitions','--stabilize-feedback','--reverse-focus',*collections(used), limit=510)
        if not fit:
            if baseline_pending:
                evaluate_full(research, 'base80_paired', ANCHOR, fixed)
                baseline_pending = False
            continue
        warm_checkpoint = WORK/fit/'candidate/checkpoint.pt'
        trained = policy(fit)
        profiles = PROFILES[:4] if number == 1 else (
            PROFILES[(number-1) % len(PROFILES)], PROFILES[(number+1) % len(PROFILES)])
        quick = []
        for i, (mode, floor, stop) in enumerate(profiles):
            ch = package(research, f'r{number:02d}_candidate{i}', trained, mode, floor=floor, stop=stop)
            if ch is None:
                continue
            n, _ = research.evaluate(f'r{number:02d}_quick{i}', ch, limit=300)
            if n:
                normal, recovery = quick_result(n)
                print(stamp(), 'short', n, normal, recovery, flush=True)
                if normal == 10 and recovery >= 22:
                    quick.append((recovery, i, mode, floor, stop, ch))
        if baseline_pending:
            evaluate_full(research, 'base80_paired', ANCHOR, fixed)
            baseline_pending = False
        for rec, i, mode, floor, stop, ch in sorted(quick, key=lambda e: e[0], reverse=True)[:2]:
            if research.work_end-time.time() < 780:
                break
            primary = evaluate_full(research, f'r{number:02d}_full{i}', ch, fixed)
            if primary is None:
                continue
            promising = primary['groups']['normal']['done']==10 and primary['groups']['recovery']['done']>=24
            full_results = [primary]
            if promising:
                speeds = (.85,.90,.95,1.) if primary['complete']==42 else (.85,.90)
                for pace in speeds:
                    if research.work_end-time.time()<780:
                        break
                    fast = package(research, f'r{number:02d}_pace{i}_{round(pace*100)}', trained,
                                   mode, pace, floor, stop)
                    if fast is None:
                        continue
                    short, _ = research.evaluate(f'r{number:02d}_pacecheck{i}_{round(pace*100)}', fast, limit=300)
                    if short is None or quick_result(short)[0] != 10 or quick_result(short)[1] < 24:
                        continue
                    full = evaluate_full(research,f'r{number:02d}_speed{i}_{round(pace*100)}',fast,fixed)
                    if full:
                        full_results.append(full)
            contenders = [s for s in full_results if s['complete']==42 and s['total']==42]
            if contenders:
                winner = max(contenders,key=rank)
                ok, robust = robust_pass(research,winner,number*10+i)
                if ok:
                    eligible.append((winner,robust))
        if number % 3 == 0 and not eligible and fixed and research.work_end-time.time()>1800:
            # Probe distribution shift without admitting it as fixed dev qualification.
            best = max(fixed,key=rank)
            profile = ('pose_sensor','vehicle','walls')[(number//3-1)%3]
            if (number, profile) not in structural_trials:
                structural_trials.add((number,profile))
                stress(research,f'r{number:02d}_stressprobe',best['path'],profile,91000+number)
        if time.monotonic()-last_progress>1200:
            report(research, final=False)
            last_progress = time.monotonic()
        if eligible and research.work_end-time.time()<2500:
            break
    finish_selection(research, eligible)
