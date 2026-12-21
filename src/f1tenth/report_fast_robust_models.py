"""Read-only development scoreboard; never selects a checkpoint from final tests."""
from datetime import datetime
import json
import numpy as np

from train_clearance_rl import ROOT,REPO,summary
from search_clearance_policy import write


def main():
    models={}
    for number in [14,15,16,17,18,19,20,21,22,23,24]:
        directories=list((ROOT/'results/imitation').glob(f'{number}_*'))
        if not directories:continue
        run=directories[0];path=run/'selection.json';history=[]
        if number not in [16,19,20]:
            if (run/'history.json').exists():history=json.loads((run/'history.json').read_text())
        elif number==16:
            if (run/'history.json').exists():
                records=json.loads((run/'history.json').read_text())
                for record in records:
                    generation=record['generation'];file=run/f'development/generation{generation}/winner.json'
                    if file.exists():
                        rows=json.loads(file.read_text())['episodes']
                        history.append(dict(stage=generation,results=dict(primary=summary(rows[:6]),stress=summary(rows[6:]))))
        elif number==19:
            if (run/'history.json').exists():
                records=json.loads((run/'history.json').read_text())
                history=[dict(stage=r['generation'],results=r['development']) for r in records if 'development' in r]
        elif number==20 and path.exists():
            history=[dict(stage=1,results=json.loads(path.read_text())['development'])]
        history=[dict(r,stage=r.get('stage',r.get('candidate',0))) for r in history if 'results' in r]
        status_file=run/'attempt_status.json'
        status=json.loads(status_file.read_text()) if status_file.exists() else None
        models[str(number)]=dict(directory=str(run.relative_to(REPO)),training_finished=path.exists() or status is not None,attempt_status=status,
            selection=json.loads(path.read_text()) if path.exists() else None,development_history=history)
    for number,data in models.items():
        selection=data['selection'] or {};selected=selection.get('selected_stage',selection.get('selected_generation',selection.get('selected_candidate',selection.get('selected_overestimate_weight'))))
        h=data['development_history'];chosen=next((r['results'] for r in h if r['stage']==selected),None)
        if chosen is None:chosen=selection.get('development')
        data['selected_development_results']=chosen
    teacher=ROOT/'results/advanced_teacher_20261205/frozen_teacher.json'
    final_reports={}
    for number in [17,19,20,21,22,23,24]:
        file=REPO/f'reports/model{number}_response_sim_final12laps_20261205.json'
        if file.exists():final_reports[str(number)]=json.loads(file.read_text())
    goal_met=any(r['simulation_target_passed'] and (REPO/f'reports/model{n}_lidar_noise12laps_20261205.json').exists() and json.loads((REPO/f'reports/model{n}_lidar_noise12laps_20261205.json').read_text())['all_12lap_trials_passed'] for n,r in final_reports.items())
    report=dict(updated_at=datetime.now().astimezone().isoformat(),
        objective=dict(simulator='identified-response ResponseSim, physical parameters unchanged',
            primary_cap8_target_mean_lap_s=15.5,minimum_continuous_laps=10,final_laps=12,
            compare_command_speed_caps_mps=[6.,8.],runtime_inputs='LiDAR + internal history only',
            no_runtime_privileged_state=True),
        status='simulation_target_achieved' if goal_met else 'development_in_progress' if any(not r['training_finished'] for r in models.values()) else 'development_complete_goal_not_met',
        models=models,privileged_teacher=json.loads(teacher.read_text()) if teacher.exists() else None,
        research_sources='reports/research/fast_robust_20261205/sources.json',
        final_reports=final_reports,simulation_target_achieved=goal_met,
        blind_final_validation_complete=bool(final_reports),physical_vehicle_validated=False,
        note='A15s survivor mean is not an all-trials completion claim. All failure counts remain explicit.')
    output=REPO/'reports/fast_robust_development_20261205.json';write(output,report)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for number,data in models.items():
        h=data['development_history']
        if not h:continue
        x=[r['stage'] for r in h]
        for index,world in enumerate(['primary','stress']):
            axes[index,0].plot(x,[r['results'][world]['completed'] for r in h],marker='o',label='Model'+number)
            axes[index,1].plot(x,[r['results'][world]['mean_lap_s'] or np.nan for r in h],marker='o',label='Model'+number)
    for index,world in enumerate(['Primary response','Response variations']):
        axes[index,0].set_title(world+' |10 continuous laps');axes[index,0].set_ylabel('Completed development trials /6')
        axes[index,0].set_ylim(-.2,6.3);axes[index,0].set_yticks(range(7));axes[index,0].legend()
        axes[index,1].set_title('Lap time of successful trials only');axes[index,1].set_ylabel('Seconds /lap')
        axes[index,1].axhline(15.5,color='grey',ls='--',label='15.5s target');axes[index,1].legend()
        for ax in axes[index]:ax.set_xlabel('DAgger stage / CEM generation (different methods)');ax.grid(alpha=.2)
    fig.suptitle('Development diagnostics | different development seed sets across experiments\n'
                 'Success requires completion AND speed; survivor means alone do not establish robustness')
    figure=REPO/'reports/figures/fast_robust_development_20261205.png';figure.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(figure,dpi=170);plt.close(fig)
    for number,data in models.items():
        if data['development_history']:
            result=data.get('selected_development_results') or data['development_history'][-1]['results']
            print('Model'+number,'finished',data['training_finished'],json.dumps(result))
    print('Written',output)


if __name__=='__main__':main()
