"""Render policy trajectories on occupancy maps using discrete 0.5 m/s colors."""
import argparse
from datetime import date
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from installation.f1tenth_gym.envs.track.track import Track
from plot_expert_trajectories import draw_map, add_speed_line, SPEED_NORM, SPEED_CMAP


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('evaluation',type=Path)
    cli=p.parse_args()
    path=next(cli.evaluation.glob('*_episodes.jsonl'),cli.evaluation/'episodes.jsonl')
    records=[json.loads(line) for line in path.read_text().splitlines()]
    names=list(dict.fromkeys(r['map'] for r in records))
    fig,axes=plt.subplots((len(names)+4)//5,5,figsize=(18,3*((len(names)+4)//5)),squeeze=False,layout='constrained')
    for ax in axes.ravel(): ax.set_visible(False)
    for ax,name in zip(axes.ravel(),names):
        ax.set_visible(True);draw_map(ax,Track.from_track_name(name))
        selected=[r for r in records if r['map']==name]
        for r in selected:
            with np.load(r['trajectory']) as data: rows=data['samples']
            add_speed_line(ax,rows[:,1:3],rows[:,3],linewidth=1.4)
        count=sum(r['outcome']=='complete' for r in selected)
        ax.set_title(f'{name}: {count}/{len(selected)} complete',fontsize=9)
        ax.set_xlabel('');ax.set_ylabel('');ax.set_xticks([]);ax.set_yticks([])
    bar=fig.colorbar(plt.cm.ScalarMappable(norm=SPEED_NORM,cmap=SPEED_CMAP),ax=list(axes.ravel()),ticks=np.arange(0,8.5,.5),shrink=.7)
    bar.set_label('Actual speed (m/s), 0.5 m/s bins')
    fig.savefig(cli.evaluation/(date.today().strftime('%Y%m%d')+'_policy_speed_routes.png'),dpi=180)
    plt.close(fig)


if __name__=='__main__':main()
