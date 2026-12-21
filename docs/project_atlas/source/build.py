"""Build an offline project learning atlas. Standard library only.
Run from anywhere: python3 docs/project_atlas/source/build.py
"""
from pathlib import Path
import json, shutil, hashlib, datetime, html, re, zipfile
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parents[1]
SRC=OUT/'source'

def load(p): return json.loads((ROOT/p).read_text())
def cp(p, name=None):
 p=ROOT/p; dest=OUT/'assets'/(name or p.name)
 shutil.copy2(p,dest)
 return 'assets/'+dest.name

def main():
 (OUT/'assets').mkdir(exist_ok=True); (OUT/'sources').mkdir(exist_ok=True)
 data=json.loads((SRC/'content.json').read_text())
 # Preserve original records verbatim, with an index that distinguishes dates and scope.
 records=[]
 files=list((ROOT/'reports').glob('*.json'))+list((ROOT/'reports').glob('*worklog.md'))
 files += [ROOT/'src/f1tenth'/n for n in ['expert_repair_report.md','expert_optimization_report.md','imitation_training_report.md']]
 files += [ROOT/'docs/TRACK_MONITOR_GUIDE.md']
 files += list((ROOT/'reports/research/fast_robust_20261205').glob('*.json'))
 for p in sorted(files):
  if not p.exists(): continue
  target=OUT/'sources'/p.name;shutil.copy2(p,target)
  records.append({'path':str(p.relative_to(ROOT)),'url':'sources/'+target.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 context=SRC/'jetson_calibration_context.json'
 shutil.copy2(context,OUT/'sources'/context.name)
 records.append({'path':'대화 발췌 / Jetson 설정 확인','url':'sources/'+context.name,'bytes':context.stat().st_size,'sha256':hashlib.sha256(context.read_bytes()).hexdigest()})
 for m in data['models']:
  p=next((ROOT/'src/f1tenth/results/imitation').glob(str(m['id'])+'_*'))
  m['folder']=str(p.relative_to(ROOT));m['evidence']=[]
  for n in ['protocol.json','run_summary.json','training_summary.json','manifest.json','summary.json','selection.json','frozen_selection.json','attempt_status.json']:
   q=p/n
   if q.exists():
    target=OUT/'sources'/('model%02d_'%m['id']+n);shutil.copy2(q,target)
    m['evidence'].append({'name':n,'url':'sources/'+target.name})
  if m['id']>=14:
   dev=load('reports/fast_robust_development_20261205.json')['models'][str(m['id'])]
   m['development']=dev.get('selected_development_results')
  # Public file existence rather than assuming every numbered attempt has an artifact.
  artifact=p/'sim2real/driving_policy.ts'
  actor=p/'sim2real/actor.pt'
  m['artifact']=str((artifact if artifact.exists() else actor).relative_to(ROOT)) if artifact.exists() or actor.exists() else None
  if m['artifact']: m['artifact_hash']=hashlib.sha256((ROOT/m['artifact']).read_bytes()).hexdigest()
  if artifact.exists():
   with zipfile.ZipFile(artifact) as z:
    found=[n for n in z.namelist() if n.endswith('/metadata.json')]
    if found:
     m['metadata']=json.loads(z.read(found[0]))
     target=OUT/'sources'/('model%02d_metadata.json'%m['id'])
     target.write_text(json.dumps(m['metadata'],ensure_ascii=False,indent=2))
     m['evidence'].append({'name':'배포 파일 내부 metadata','url':'sources/'+target.name})
 data['sources']=records
 data['results24']=load('reports/model24_fast_robust_response_summary_20261205.json')['response_results']
 data['noise24']=load('reports/model24_fast_robust_response_summary_20261205.json')['lidar_noise']['summary']
 data['matched567']=load('reports/model5_model6_model7_matched_simulation_20261126.json')['models']
 data['research']=load('reports/research/fast_robust_20261205/sources.json')
 data['geometry']=load('reports/model24_map_geometry_20261205.json')['overall']
 data['built_at']=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec='seconds')
 # Curated figures keep original axes, units and failure results.
 figs=['final2500_20261110','sim6mps_20261112','raceline_paths_20261125','raceline_laptimes_20261125','small_maps_expert_20261125','model7_expert_lat4_lat5_lat5p3_lat6_20261126','model6_model7_real_collision_replay_20261126','model5_gain_speed_comparison_20261126','qualifying_model5_left_passage_collision_20261201','model5_leftassist_v2_limit6_collision_scans_20261201','model8_qualifying_20261201','model8_two_real_collisions_timeline_20261203','model8_two_real_collisions_scans_20261203','model8_response_active_limit3_20261203','model8_response_active_limit6_20261203','model9_independent_raw8_erpm_response_20261204_same_commands','model9_independent_raw8_erpm_response_20261204_trajectories','model10_response_8mps_speed_choice_20261204','model11_fast_response_training_20261204','fast_robust_development_20261205','model24_fast_robust_response_20261205','model24_cold_corner_recovery_20261205','model24_map_geometry_variants_20261205','model24_map_geometry_results_20261205','model24_map_geometry_failures_20261205','track_monitor_desktop_20261204']
 for name in figs:cp('reports/figures/'+name+'.png')
 for folder,vid,alias in [('model24_response_sim_12laps_20261205','response_sim_12laps.mp4','model24'),('real_like_fast_expert_20261204','fast_expert_real_like_5laps.mp4','expert')]:
  base='src/f1tenth/video/'+folder+'/'
  cp(base+vid,alias+'.mp4');cp(base+'preview.png',alias+'_preview.png')
  shutil.copy2(ROOT/(base+'manifest.json'),OUT/'sources'/(alias+'_video_manifest.json'))
 for n in [6,7,8]:
  for p in (ROOT/'lecture note').glob(str(n)+'.*.pdf'):
   if 'docx' not in p.name:
    shutil.copy2(p,OUT/'sources'/('lecture'+str(n)+'.pdf'));break
 payload=json.dumps(data,ensure_ascii=False).replace('</','<\\/')
 page=(SRC/'template.html').read_text().replace('<!--CHAPTERS-->',(SRC/'chapters.html').read_text()).replace('/*STYLE*/',(SRC/'style.css').read_text()).replace('/*APP*/',(SRC/'app.js').read_text()).replace('/*DATA*/',payload)
 (OUT/'index.html').write_text(page)
 (OUT/'catalog.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
 manifest={'built_at':data['built_at'],'models':24,'records':len(records),'entry':'index.html','offline':True,'files':[]}
 for p in sorted(OUT.rglob('*')):
  if p.is_file() and p.name not in ['manifest.json','verification.json'] and 'qa' not in p.parts:
   manifest['files'].append({'path':str(p.relative_to(OUT)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
 (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
 print(json.dumps({'entry':str(OUT/'index.html'),'models':len(data['models']),'records':len(records),'files':len(manifest['files']),'megabytes':round(sum(x['bytes'] for x in manifest['files'])/1e6,1)},ensure_ascii=False))
if __name__=='__main__': main()
