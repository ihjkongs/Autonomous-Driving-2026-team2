"""Matched-condition LiDAR-only baseline on the reconstructed qualifying track."""
import argparse,json
from train_small_map_policy import configuration
from utils.policy_evaluation import evaluate_policy
from utils.expert_config import ROOT

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--models',type=int,nargs='+',default=[5,6,7]);cli=parser.parse_args()
    args=configuration(ROOT/'configs/experiment_qualifying_6mps.yaml');args.evaluation_laps=3
    output=ROOT/'results/qualifying_20261201/baseline';output.mkdir(parents=True,exist_ok=True);report=ROOT.parents[1]/'reports/qualifying_baselines_20261201.json';scores=json.loads(report.read_text()) if report.exists() else {}
    for number in cli.models:
        run=next((ROOT/'results/imitation').glob(str(number)+'_*'))
        summary,records=evaluate_policy(args,run/'sim2real/driving_policy.ts',None,['Qualifying_20261201'],[613,22817],['cl_grid_static','cl_random_static'],output/str(number),workers=4)
        scores[str(number)]=summary
    report.write_text(json.dumps(scores,indent=2)+'\n');print(scores)
if __name__=='__main__':main()
