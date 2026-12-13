"""Bounded unattended experiment controller. State/checkpoints survive chat disconnects.

Selection uses train/dev only. A frozen held-out test suite is consumed once, at
the end, and its scores cannot feed another optimization round in this run.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import shutil

from common import ROOT, SRC, MAPS, RUNS, atomic_json, sha, stop_requested

PYTHON=sys.executable
BASE_K9=ROOT.parent/'k9_trial/models/driving_policy_99d_K9_A7_0039m_off.ts'
GENERAL=SRC/'results/hj/261204/94c_final/driving_policy_94c_s1_clip10f11.ts'
INITIAL_WEIGHTS=ROOT/'upstream/.local/hj/disposable/261204/94c/runs/s1/weights.pt'
CHILD=None


def summarize(rows):
    complete=[r for r in rows if r.get('outcome')=='complete' and r.get('laps_done',0)>=r.get('laps',5)]
    failures=[r for r in rows if r not in complete]
    stats=dict(tests=len(rows),completed=len(complete),completion_rate=len(complete)/max(1,len(rows)),
               outcomes=dict(Counter(r['outcome'] for r in rows)),
               wall_contacts=sum(bool(r.get('wall_contact')) for r in rows),
               car_contacts=sum(bool(r.get('car_contact')) for r in rows),
               native_collision_stops=sum(bool(r.get('native_collision')) for r in rows),
               overtakes=sum(r.get('overtakes',0) for r in rows),
               pass_opportunity_tests=sum(bool(r.get('pass_opportunity')) for r in rows),
               successful_pass_opportunities=sum(bool(r.get('pass_opportunity') and r.get('overtakes',0)>0 and r in complete) for r in rows),
               failure_ids=[r['id'] for r in failures])
    times=[sum(r.get('lap_times_s',[]))/max(1,len(r.get('lap_times_s',[]))) for r in complete]
    stats['mean_completed_lap_s']=sum(times)/len(times) if times else None
    stats['all_tests_complete_without_contact']=bool(rows and not failures and not stats['wall_contacts'] and not stats['car_contacts'])
    return stats


def write_status(run,stage,**extra):
    cfg=json.loads((run/'config.json').read_text())
    state=dict(stage=stage,pid=os.getpid(),updated_at=datetime.now(timezone.utc).isoformat(),
               deadline=datetime.fromtimestamp(cfg['deadline_unix'],timezone.utc).isoformat(),
               hours_remaining=max(0.,(cfg['deadline_unix']-time.time())/3600),physical_vehicle_validated=False,**extra)
    atomic_json(run/'status.json',state)
    text='# 본선 일반화·추월 모델 작업 상태\n\n'
    text+='상태: **%s**\n\n'%stage
    text+='갱신: `%s` / 남은 시간 약 %.1f시간\n\n'%(state['updated_at'],state['hours_remaining'])
    text+='예선 원본 K9는 보존. 실제 차량 명령이나 배포는 수행하지 않는다.\n\n'
    text+='학습 50맵 / 개발 10맵 / 최종 평가 20맵. 상한 6·8m/s, 명령 가감속 4/7.\n\n'
    text+='목표: 접촉 없이 5랩 연속 완주를 우선하고, 통과 후보 사이에서 빠르기와 추월 성능을 비교.\n\n'
    for k,v in extra.items():text+='- **%s**: `%s`\n'%(k,v)
    (run/'STATUS.md').write_text(text)


def terminate_child():
    global CHILD
    if CHILD is not None and CHILD.poll() is None:
        # Each child has a fresh process group containing only this experiment's workers.
        os.killpg(CHILD.pid,signal.SIGTERM)
        try:CHILD.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(CHILD.pid,signal.SIGKILL);CHILD.wait(timeout=5)


def on_signal(signum,frame):
    terminate_child()
    raise KeyboardInterrupt('Controller interrupted by signal %s'%signum)


def execute(run,command,label,max_seconds=7200):
    global CHILD
    cfg=json.loads((run/'config.json').read_text())
    if stop_requested(run):raise TimeoutError('Authorized execution deadline or STOP reached')
    if shutil.disk_usage(run).free<20*2**30:raise RuntimeError('Less than20GiB available; checkpointed stop')
    write_status(run,label,command=command)
    with (run/(label+'.log')).open('a') as log:
        log.write('\nSTART '+datetime.now().isoformat()+'\n');log.flush()
        env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
                 NUMBA_NUM_THREADS='1',PYTHONWARNINGS='ignore',MPLBACKEND='Agg',PYTHONDONTWRITEBYTECODE='1')
        CHILD=subprocess.Popen(command,cwd=str(ROOT.parent),stdout=log,stderr=subprocess.STDOUT,
                               env=env,start_new_session=True)
        end=min(time.time()+max_seconds,cfg['deadline_unix']-90)
        last=0.
        while CHILD.poll() is None:
            if time.time()>=end or (run/'STOP').exists():
                terminate_child();raise TimeoutError('Stage timeout, deadline or STOP: '+label)
            if time.time()-last>30:
                last=time.time();write_status(run,label,child_pid=CHILD.pid,log=str(run/(label+'.log')))
            time.sleep(2)
        code=CHILD.returncode;CHILD=None
        if code:raise RuntimeError('%s exited%d; see%s'%(label,code,run/(label+'.log')))


def batch(run,label,jobs):
    path=run/'jobs'/(label+'.json');atomic_json(path,jobs)
    out=run/'results'/label
    execute(run,[PYTHON,str(ROOT/'run_jobs.py'),str(path),str(out),'--run',str(run),'--workers','3'],label)
    summary=json.loads((out/'summary.json').read_text())
    if summary['completed']!=summary['planned']:raise RuntimeError('Incomplete job batch '+label)
    errors=[r for r in summary['results'] if r['outcome']=='error']
    if errors:raise RuntimeError('Simulator exception in '+label+': '+errors[0].get('traceback',''))
    return summary['results']


def collect_jobs(run,stage,maps,policy=None,round_index=0):
    jobs=[]
    scenarios=['solo','solo','follow','pass','stop','variable']
    for i,name in enumerate(maps):
        for k,scenario in enumerate(scenarios):
            cap=8.
            ident='%s_%03d_%s%d'%(stage,i,scenario,k)
            jobs.append(dict(id=ident,map=name,seed=4100000+round_index*10000+i*31+k,
                cap=cap,laps=1,scenario=scenario,plant='PF' if round_index<2 else ['PF','PF','slow_steer','strong_steer'][k%4],
                role='dagger' if policy else 'teacher',policy=policy,
                collect=True,output=str(run/'datasets'/stage/(ident+'.npz')),
                beta=max(.04,.30*math.exp(-round_index/5)),teacher_prefix=12 if policy else 0,
                randomized=round_index>=2,sensor_noise=round_index>=1,
                lateral_acceleration=[3.2,3.8,4.4,4.9][min(3,round_index//4)],
                opponent_speed=(1.+(i%5)*.2) if scenario=='pass' else 1.4+(i+k)%7*.3,
                lead_distance=3.5+(i%3)*1.2,stop_duration_s=2.,
                trace=(i<2 and k in (0,3)),trace_output=str(run/'traces'/(ident+'.npz'))))
    return jobs


def eval_jobs(run,label,maps,policy,laps=1,seeds=1,final=False,full=False):
    jobs=[]
    scenarios=('solo','follow','stop','pass','variable') if (full or final) else ('solo','pass','stop')
    for i,name in enumerate(maps):
        for cap in (6.,8.):
            for seed_index in range(seeds):
                for k,scenario in enumerate(scenarios):
                    ident='%s_m%02d_c%d_s%d_%s'%(label,i,cap,seed_index,scenario)
                    jobs.append(dict(id=ident,map=name,seed=(7300000 if final else 6200000)+i*1000+seed_index*31+k,
                        cap=cap,laps=laps,scenario=scenario,plant=['PF','slow_steer','weak_brake'][seed_index%3] if final else 'PF',
                        role='heldout_test' if final else 'development',policy=str(policy),
                        randomized=seed_index>0,sensor_noise=True,
                        lead_distance=4.,opponent_speed=1.5 if scenario=='pass' else 1.5+(i%5)*.4,
                        stop_duration_s=2.,trace=final and i<2 and seed_index==0,
                        trace_output=str(run/'traces'/(ident+'.npz'))))
    return jobs


def rank(stats):
    # No fast incomplete episode can beat a completed episode on the primary key.
    return (stats['completion_rate'],stats['completed'],bool(stats['successful_pass_opportunities']),
            -(stats['mean_completed_lap_s'] or 1e9),stats['successful_pass_opportunities'])


def contract(run,policy):
    import torch
    import numpy as np
    torch.set_num_threads(1)
    model=torch.jit.load(str(policy),map_location='cpu').eval()
    rng=np.random.default_rng(20261213)
    data=rng.uniform(.02,30.,(512,4320)).astype(np.float32)
    times=[];maximum=0.;minimum=100.;speedmax=0.
    with torch.inference_mode():
        for i in range(len(data)):
            x=torch.from_numpy(data[i:i+1]);t=time.perf_counter();y=model(x);elapsed=time.perf_counter()-t
            yy=y.numpy()
            assert yy.shape==(1,2) and np.isfinite(yy).all()
            maximum=max(maximum,float(abs(yy[0,0])));minimum=min(minimum,float(yy[0,1]));speedmax=max(speedmax,float(yy[0,1]))
            if i>=12:times.append(elapsed*1000)
        x=torch.from_numpy(data[:32]);difference=float(abs(model(x)-model(x.clamp(max=10.))).max())
    passed=maximum<=.480001 and minimum>=0. and speedmax<=8.000001 and difference<1e-6
    result=dict(passed=passed,policy_sha256=sha(policy),max_steer_rad=maximum,min_speed_mps=minimum,
                max_speed_mps=speedmax,clamp_error=difference,cpu_p95_ms=float(np.quantile(times,.95)),
                scope='Laptop CPU contract only; Jetson timing and physical driving unvalidated')
    atomic_json(run/'contract.json',result)
    return result


def report(run,state,error=None):
    candidates=json.loads((run/'candidates.json').read_text()) if (run/'candidates.json').exists() else []
    final=json.loads((run/'final_summary.json').read_text()) if (run/'final_summary.json').exists() else None
    cfg=json.loads((run/'config.json').read_text())
    text='# 본선 다중 맵·상대차 모델 결과\n\n'
    text+='상태: **%s**. 실차 검증: **수행하지 않음**.\n\n'%state
    if error:text+='중단 또는 실패 원인: `%s`\n\n'%error
    text+='사용자 조건: 학습50맵, 별도 개발10·평가20맵, 단일 경로 폐회로, 추월 포함, 최대48시간.\n\n'
    text+='속도상한6·8m/s, 명령 가속4·감속7. PF 계열 응답 및 지연은 시뮬 가설이며 전기적 VESC 보호를 재현하지 않는다.\n\n'
    text+='학습: 지도·위치·상대차 상태를 아는 교사의 행동을4프레임 라이다 학생에 증류하고 DAgger로 방문 상태를 추가한다. 학생 입력에는 지도·위치·상대차 정답을 제공하지 않는다. 출력은 조향±0.48rad, 속도0~8m/s다.\n\n'
    text+='추월: 폭과 곡률이 허용하는 구간에서만 교사가 시도한다. 공간이 부족한 구간에서는 추종·감속·정지한다.\n\n'
    text+='| 후보 | 개발 완주/시험 | 추월 | 완주한 시험 평균 랩(s) |\n|---|---:|---:|---:|\n'
    for c in candidates:
        s=c['screen'];t=s.get('mean_completed_lap_s')
        text+='| %s | %d/%d | %d | %s |\n'%(c['name'],s['completed'],s['tests'],s['overtakes'],'%.2f'%t if t else '—')
    text+='\n실패한 시험을 제외한 랩타임만으로 모델을 선택하지 않는다. 서로 다른 단계의 교사/학생 자료는 각각 기록한다.\n\n'
    if final:
        s=final['summary'];text+='최종 별도 맵 시험: **%d/%d 완주**, 차체 접촉%d, 벽 접촉%d, native collision 정지%d.\n\n'%(s['completed'],s['tests'],s['car_contacts'],s['wall_contacts'],s['native_collision_stops'])
        text+='종합 판정: **%s**\n\n'%final['decision']
    else:text+='최종 별도 맵 검증이 끝나지 않았으므로 본선 성능 통과로 판단하지 않는다.\n\n'
    text+='실제 코스와 상대차 동역학, 타이어·배터리 상태는 다를 수 있다. 관찰된 테스트 통과는 모든 상황의 무충돌 보장이 아니다.\n\n'
    text+='파일: `config.json`, `status.json`, `candidates.json`, `results/`, `stages/`, `traces/`, `final_summary.json`, `contract.json`.\n\n'
    text+='원본K9 및 외부 원자료는 변경하지 않았다. 체크포인트와 원본 교사 데이터는 별도 작업 폴더에 남긴다.\n\n'
    text+='방법 참고: [DAgger](https://proceedings.mlr.press/v15/ross11a.html). RLPD 문헌도 검토했지만 이 실행의 실제 학습 방식은 지도학습·DAgger이며, SAC/RLPD를 수행했다고 표시하지 않는다.\n'
    (run/'REPORT.md').write_text(text)


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args()
    run=a.run.resolve();run.mkdir(parents=True,exist_ok=True)
    signal.signal(signal.SIGTERM,on_signal);signal.signal(signal.SIGINT,on_signal)
    cfg=json.loads((run/'config.json').read_text())
    # Exclusive lock prevents accidental duplicate training controllers.
    import fcntl
    lock=(run/'controller.lock').open('w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    lock.write(str(os.getpid()));lock.flush()
    manifest=json.loads((MAPS/'manifest.json').read_text())
    frozen=json.loads((run/'FROZEN_PROTOCOL.json').read_text())
    if sha(MAPS/'manifest.json')!=frozen['maps_manifest_sha256']:
        raise RuntimeError('Map manifest changed after protocol freeze')
    if sha(run/'jobs/heldout_template.json')!=frozen['heldout_jobs_sha256']:
        raise RuntimeError('Held-out suite changed after protocol freeze')
    names={s:[m['name'] for m in manifest['maps'] if m['split']==s] for s in ('train','dev','test')}
    assert {k:len(v) for k,v in names.items()}=={'train':50,'dev':10,'test':20}
    candidates=json.loads((run/'candidates.json').read_text()) if (run/'candidates.json').exists() else []
    try:
        for label,path in [('reference_k9',BASE_K9),('reference_general',GENERAL)]:
            if not path.exists():continue
            if not (run/(label+'.json')).exists():
                rows=batch(run,label,eval_jobs(run,label,names['dev'],path,laps=1))
                atomic_json(run/(label+'.json'),summarize(rows))
        teacher_file=run/'teacher_episodes.json'
        if teacher_file.exists():base=json.loads(teacher_file.read_text())
        else:
            rows=batch(run,'teacher_collection',collect_jobs(run,'teacher',names['train']))
            # Failed teacher rollouts are never positive demonstrations.
            base=[r for r in rows if r['outcome']=='complete']
            atomic_json(teacher_file,base)
            covered={r['map'] for r in base}
            if len(covered)!=50:raise RuntimeError('Expert has no complete demonstration on%d training maps'%(50-len(covered)))
        init=str(INITIAL_WEIGHTS);recent=[];full_candidates=[]
        # An iteration cap must not prematurely end a still-improving authorized48h search.
        for round_index in range(200):
            remaining=cfg['deadline_unix']-time.time()
            if remaining<6*3600:break
            stage='round_%02d'%round_index;stage_dir=run/'stages'/stage
            if round_index:
                previous=next((c for c in candidates if c['name']=='round_%02d'%(round_index-1)),None)
                prev=previous['policy'] if previous else None
                rows=batch(run,stage+'_collect',collect_jobs(run,stage,names['train'],policy=prev,round_index=round_index))
                # Visited learner states keep teacher queries; exclude invalid simulator runs.
                recent.append([r for r in rows if r['outcome'] not in ('error','deadline')])
                recent=recent[-3:]
            episodes=base+[r for chunk in recent for r in chunk]
            if round_index>=5 and round_index%5==0 and candidates:
                qualified=[c for c in candidates if c.get('five_lap',{}).get('all_tests_complete_without_contact')]
                if qualified:
                    restart=max(qualified,key=lambda c:rank(c['five_lap']))
                else:
                    restart=max(candidates,key=lambda c:rank(c['screen']))
                init=restart['weights']
            specification=dict(run=str(run),output=str(stage_dir),episodes=episodes,initialization=init,
                               updates=16000 if round_index==0 else 10000,
                               lr=1e-4 if round_index<5 else 5e-5,seed=5100000+round_index)
            specfile=run/'jobs'/(stage+'_train.json');atomic_json(specfile,specification)
            if not (stage_dir/'result.json').exists():
                execute(run,[PYTHON,str(ROOT/'train_stage.py'),str(specfile)],stage+'_train',max_seconds=10800)
            trained=json.loads((stage_dir/'result.json').read_text())
            if trained['interrupted']:break
            init=trained['weights']
            existing=next((c for c in candidates if c['name']==stage),None)
            if existing:
                c=existing
            else:
                rows=batch(run,stage+'_screen',eval_jobs(run,stage,names['dev'],trained['policy'],laps=1))
                c=dict(name=stage,policy=trained['policy'],weights=init,screen=summarize(rows),round=round_index)
                candidates.append(c);atomic_json(run/'candidates.json',candidates);report(run,'RUNNING')
            # Cache is reproducible from immutable episode NPZs; keep raw datasets/checkpoints.
            cache=stage_dir/'data'
            if cache.is_dir():shutil.rmtree(str(cache))
            if (round_index>=2 and c['screen']['completion_rate']>=.95) or round_index%4==3:
                if 'five_lap' not in c:
                    rows=batch(run,stage+'_5lap',eval_jobs(run,stage+'_5lap',names['dev'],trained['policy'],laps=5,seeds=2,full=True))
                    c['five_lap']=summarize(rows);atomic_json(run/'candidates.json',candidates)
                full_candidates.append(c)
            qualified=[c0 for c0 in candidates if c0.get('five_lap',{}).get('all_tests_complete_without_contact')
                       and c0['five_lap']['successful_pass_opportunities']>0]
            # Preserve a safe candidate and still compare faster successors before final selection.
            if qualified:
                first=min(q['round'] for q in qualified)
                if round_index>=first+6 and len(qualified)>=2:break
        if not candidates:raise RuntimeError('No trained candidate produced')
        evaluated=[c for c in candidates if 'five_lap' in c]
        selected=max(evaluated or candidates,key=lambda c:rank(c.get('five_lap',c['screen'])))
        atomic_json(run/'selected.json',dict(selected,selection_uses='Development maps only; no test scores'))
        # Exactly one selected candidate. Test scores cannot affect model weights or selection.
        if not (run/'final_summary.json').exists() and not stop_requested(run):
            jobs=json.loads((run/'jobs/heldout_template.json').read_text())
            for job in jobs:job['policy']=selected['policy']
            rows=batch(run,'heldout_final',jobs)
            summary=summarize(rows)
            pass_rate=summary['successful_pass_opportunities']/max(1,summary['pass_opportunity_tests'])
            qualified=summary['all_tests_complete_without_contact'] and summary['pass_opportunity_tests']>=10 and pass_rate>=.8
            atomic_json(run/'final_summary.json',dict(selected=selected,summary=summary,
                        pass_success_rate=pass_rate,decision='SIMULATION_CRITERIA_PASSED' if qualified else 'CRITERIA_NOT_MET',
                        physical_vehicle_validated=False,test_suite_frozen_before_training=True))
        contract(run,selected['policy'])
        report(run,'COMPLETE');write_status(run,'COMPLETE',selected_policy=selected['policy'],report=str(run/'REPORT.md'))
    except (Exception,KeyboardInterrupt) as exc:
        terminate_child()
        import traceback
        atomic_json(run/'failure.json',dict(error=str(exc),traceback=traceback.format_exc(),time=time.time()))
        report(run,'STOPPED_INCOMPLETE',str(exc));write_status(run,'STOPPED_INCOMPLETE',error=str(exc),report=str(run/'REPORT.md'))
        raise


if __name__=='__main__':main()
