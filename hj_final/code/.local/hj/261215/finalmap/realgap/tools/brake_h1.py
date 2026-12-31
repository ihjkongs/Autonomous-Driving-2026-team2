"""직선2 끝(헤어핀1 진입) 제동 시점을 랩별로 비교(12/17 03:25). 모델 출력이 5.5 위에서 4.5 아래로 떨어지는 순간 = 제동 시작. 위치 = 12/16 위치 맞춤 스캔과 가장 비슷한 자세."""
import numpy as np
RG='/home/rtoslab/workspace/2026-2-rccar/Autonomous-Driving-2026-team2/.local/hj/261215/finalmap/realgap/'
L=np.load(RG+'scancmp/lr.npz'); R=np.minimum(L['real'],10.); P=L['pose']; th=np.linspace(-135,135,1080); f5=np.abs(th)<=5; f15=np.abs(th)<=15
def where(sc):
    d=np.mean(np.abs(R-np.minimum(sc,10.)),1); i=np.argmin(d); return P[i,0],P[i,1],d[i]
for nm,b in (('F62 12/16 22:14','hj1216_F62_lim8_2214'),('F65 12/16 22:18','hj1216_F65_solo_lim8_2218'),('F68 02:28','hj1217_F68_solo_lim8_0228'),('F66 02:31','hj1217_F66_solo_lim8_0231'),('F66 gain3500 02:33','hj1217_F66_solo_lim8_gain3500_0233')):
    D=np.load(RG+b+'.npz'); g=np.load(RG+'g_'+b+'.npz'); st=D['scan_t']; S=np.minimum(D['scan'],10.); t=g['t']; pv=g['pred_v']; v=g['v']; print('==',nm)
    k=1; n=0
    while k<len(t)-60:
        if pv[k]<4.5 and pv[k-1]>=4.5 and pv[max(k-30,0):k].max()>5.5 and v[k]>4.5:
            i=np.argmin(np.abs(st-t[k])); x,y,dd=where(S[i])
            if x<-9.5 and y>3.2 and dd<.45:
                j=slice(k,k+75); i2=np.argmin(np.abs(st-(t[k]+.3)))
                vmin=v[j].min(); fmin=min(S[ii][f15].min() for ii in range(i,min(i+40,len(st))))
                print('  t %6.1f 제동 시작: 위치 x %+6.2f y %+5.2f | 그때 바퀴 속도 %.2f (직전 최고 %.2f) | 정면 ±5° 거리 %.2f m | 0.2 s 뒤 모델 %.2f | 이후 1.5 s 속도 최저 %.2f, 정면 ±15° 최소 %.2f m%s'%(t[k],x,y,v[k],v[max(k-40,0):k+10].max(),np.median(S[i][f5]),pv[min(k+10,len(pv)-1)],vmin,fmin,'  ← 벽 접촉' if fmin<.2 else ''))
                n+=1; k+=100; continue
        k+=1
    if n==0: print('  (해당 없음)')
