"""Render the median successful frozen12lap trial, directly from audited traces.

Read-only visualization. It never drives the car or selects a model checkpoint.
The display is10Hz, not a continuous-time collision certificate.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import cv2
import imageio_ffmpeg
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np
from PIL import Image
from ruamel.yaml import YAML
from train_clearance_rl import ROOT,REPO,MAP,sha
from render_real_like_expert import rectangle
from search_clearance_policy import write


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',type=int,required=True);cli=parser.parse_args()
    source=REPO/f'reports/model{cli.model}_response_sim_final12laps_20261205.json';report=json.loads(source.read_text())
    directory=REPO/report['episode_directory']/'primary/candidate/cap8'
    episodes=[(p,json.loads(p.read_text())) for p in directory.glob('*.json')]
    good=sorted([(p,r) for p,r in episodes if r['outcome']=='complete'],key=lambda x:x[1]['elapsed_s'])
    if not good:raise ValueError('No completed trial to visualize')
    file,row=good[len(good)//2];trace=np.asarray(row['trace']);times=trace[:,0]
    if row['required_laps']!=12:raise ValueError('Expected12laps')
    output=ROOT/f'video/model{cli.model}_response_sim_12laps_20261205';output.mkdir(parents=True,exist_ok=True)
    spec=YAML(typ='safe').load(MAP.read_text());img=np.asarray(Image.open(MAP.parent/spec['image']).convert('L'))[::-1]
    ox,oy=spec['origin'][:2];res=spec['resolution'];extent=[ox,ox+img.shape[1]*res,oy,oy+img.shape[0]*res]
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'figure.facecolor':'#0b1424',
        'axes.facecolor':'#131e30','text.color':'#e5edf7','axes.labelcolor':'#c0ccdc','xtick.color':'#a5b7cd','ytick.color':'#a5b7cd','axes.edgecolor':'#43516a'})
    fig=plt.figure(figsize=(12,7),dpi=100)
    fig.text(.04,.95,f'MODEL {cli.model} / RESPONSE SIM / 12 CONTINUOUS LAPS',fontsize=18,weight='bold')
    fig.text(.04,.91,'LiDAR-only policy | identified vehicle response | 1x playback | no reset',color='#a5b7cd')
    ax=fig.add_axes([.055,.34,.89,.5]);ax.set_aspect('equal');ax.imshow(img,cmap='gray',origin='lower',extent=extent,vmin=0,vmax=255)
    ax.set_xlim(extent[:2]);ax.set_ylim(extent[2:]);ax.set_xlabel('Map x (m)');ax.set_ylabel('Map y (m)')
    trail,=ax.plot([],[],color='#43d8c2',lw=1.1,animated=True)
    body=Polygon(np.zeros((4,2)),facecolor='#ef6b42',edgecolor='#6d1e10',lw=1,animated=True);ax.add_patch(body)
    nose,=ax.plot([],[],color='#ef6b42',lw=2,animated=True)
    hud=fig.text(.04,.855,'',fontsize=12,animated=True)
    sp=fig.add_axes([.065,.105,.4,.14]);st=fig.add_axes([.56,.105,.38,.14])
    for a in [sp,st]:a.set_xlim(-10,0);a.set_xlabel('Seconds before current frame');a.grid(alpha=.2)
    sp.set_ylim(0,9);sp.set_ylabel('Speed (m/s)');st.set_ylim(-.52,.52);st.set_ylabel('Steer (rad)')
    cv,=sp.plot([],[],color='#eeb750',label='Command',animated=True);av,=sp.plot([],[],color='#43d8c2',label='Vehicle',animated=True)
    cs,=st.plot([],[],color='#eeb750',animated=True)
    sp.legend(loc='upper left',fontsize=8,facecolor='#131e30',labelcolor='#e5edf7',ncol=2)
    fig.text(.04,.025,'Simulation, not a real-car video. Full-body scoring at40Hz; visualization at10Hz. Finite tested conditions, not universal safety.',fontsize=9,color='#a5b7cd')
    artists=[trail,body,nose,hud,cv,av,cs];fig.canvas.draw();background=fig.canvas.copy_from_bbox(fig.bbox)
    video=output/'response_sim_12laps.mp4';writer=imageio_ffmpeg.write_frames(str(video),(1200,700),fps=10,codec='libx264',pix_fmt_out='yuv420p',macro_block_size=2,quality=None,ffmpeg_log_level='error',output_params=['-crf','21','-preset','fast','-movflags','+faststart','-threads','2']);writer.send(None)
    crossings=np.cumsum(row['lap_times_s']);poster_index=int(np.argmin(abs(times-min(20.,times[-1]/2))))
    try:
        for i,t in enumerate(times):
            fig.canvas.restore_region(background);x,y,yaw,v,steering,speed=trace[i,1:7]
            start=np.searchsorted(times,t-10);recent=slice(start,i+1)
            trail.set_data(trace[max(0,i-300):i+1,1],trace[max(0,i-300):i+1,2]);body.set_xy(rectangle(x,y,yaw))
            nose.set_data([x,x+.6*np.cos(yaw)],[y,y+.6*np.sin(yaw)])
            completed=min(12,int(np.sum(crossings<=t)));hud.set_text(f'Time {t:6.1f}s | laps {completed}/12 | vehicle {v:.2f}m/s | target {speed:.2f}m/s | mean lap {row["elapsed_s"]/12:.3f}s')
            cv.set_data(times[recent]-t,trace[recent,6]);av.set_data(times[recent]-t,trace[recent,4]);cs.set_data(times[recent]-t,trace[recent,5])
            for a in artists:(a.axes.draw_artist(a) if a.axes else fig.draw_artist(a))
            frame=np.asarray(fig.canvas.buffer_rgba())[:,:,:3].copy();writer.send(frame)
            if i==poster_index:Image.fromarray(frame).save(output/'preview.png')
            if i%300==0:print('[Video]',i,'/',len(trace),flush=True)
    finally:writer.close();plt.close(fig)
    cap=cv2.VideoCapture(str(video));frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=cap.get(cv2.CAP_PROP_FPS);ok,frame=cap.read();cap.release()
    if not ok or frames!=len(trace) or abs(frames/fps-row['elapsed_s'])>.11:raise RuntimeError('Video verification failed')
    write(output/'manifest.json',dict(model=cli.model,created_at=datetime.now().astimezone().isoformat(),policy_sha256=row['policy_sha256'],
        reference_episode=str(file.relative_to(REPO)),reference_episode_sha256=sha(file),reference_report_sha256=sha(source),
        selection_for_display='Median elapsed time among completed primary cap8 trials; never used to select weights',
        seed=row['seed'],required_laps=12,mean_lap_s=row['elapsed_s']/12,outcome=row['outcome'],
        visualization_hz=10.,physical_collision_scoring_hz=40.,video=str(video.relative_to(REPO)),video_sha256=sha(video),
        source_sha256=sha(Path(__file__)),physical_vehicle_recording=False))
    print('[Done]',video,flush=True)


if __name__=='__main__':main()
