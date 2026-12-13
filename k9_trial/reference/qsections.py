"""예선 지도(Qualifying_20261201) 공식 구간 8개 — 모든 보고서·그림·스크립트가 이것 하나를 쓴다 (12/9 사용자 결정).

진행 순서 (윗 직선부터, 반시계):
  1 직선1   윗 직선 (랩 선 포함)
  2 헤어핀1 좌 (왼쪽 위)
  3 헤어핀2 우
  4 헤어핀3 좌 (왼쪽 아래)
  5 직선2   아랫 직선 (가운데 빠른 우 굽이 포함)
  6 헤어핀4 좌 (오른쪽 아래)
  7 헤어핀5 우
  8 헤어핀6 좌 (오른쪽 위)

좌표
  s_cl : 지도 중심선 CSV 호 길이(57.99 m, 시뮬과 같음, CSV 첫 점 = 0)
  s    : 구간 1 시작 게이트 = 0 인 거리 (s = (s_cl - 1.4) mod L). 그림 가로축은 모두 이것.
  랩 선 : 그대로 둔다(s_cl 8.83 = s 7.43, 구간 1 안). 랩 시간은 바뀌지 않는다.
  경계 : 그 점의 중심선 법선으로 트랙 폭 전체를 가로지르는 게이트 선분(qual_sections.json 'gate').
예전 이름 → 새 이름: 직선2→1 직선1, C 좌→2 헤어핀1, D 우→3 헤어핀2, A 좌→4 헤어핀3, 직선1→5 직선2,
  B 좌 헤어핀→6 헤어핀4, B 출구 우→7 헤어핀5, 좌→8 헤어핀6.  (예전 '직선1'과 새 '직선1'은 서로 다른 직선이다!)
예전 리스크 보고서 좌표 s_risk(랩 선 = 36, 한 바퀴 52.5 m)는 risk_to_s()로 바꾼다.
"""
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
J = json.load(open(HERE / 'qual_sections.json'))
L = J['L']
S0 = J['s0_cl']
LAP_S = J['lap_s']
SECTIONS = J['sections']                       # [{no, name, kind, dir, desc, old, s_cl:[a,b], s:[a,b], len, gate}]
EDGES = [sec['s'][0] for sec in SECTIONS] + [L]
NAMES = [sec['name'] for sec in SECTIONS]
LABELS = [f"{sec['no']} {sec['name']}" for sec in SECTIONS]


def s_from_cl(s_cl):
    return (np.asarray(s_cl, float) - S0) % L


def section_of(s):
    """새 s → 구간 번호(1–8). NaN → 0."""
    s = np.asarray(s, float)
    k = np.searchsorted(EDGES, np.nan_to_num(s, nan=-1), side='right')
    return np.where(np.isfinite(s), np.clip(k, 1, 8), 0)


def risk_to_s(s_risk):
    """예전 리스크 보고서 s(0–52.5) → 새 s. 12/8 실차 위치 추정에서 만든 대응표(0.25 m 간격) 보간."""
    tb = np.array(J['risk_table'])          # [[s_risk, s], ...]
    x = np.asarray(s_risk, float)
    u = np.unwrap(tb[:, 1] / L * 2 * np.pi) / (2 * np.pi) * L
    return np.interp(x, tb[:, 0], u, period=None) % L


def bands(ax, labels=True, fs=8, alpha=.05, lap=True, y=0.97):
    """matplotlib 축에 구간 띠·이름·랩 선."""
    for i, sec in enumerate(SECTIONS):
        a, b = sec['s']
        if i % 2 == 1: ax.axvspan(a, b, color='#000000', alpha=alpha, lw=0, zorder=0)
        if labels:
            ax.text((a + b) / 2, y, f"{sec['no']} {sec['name']}", transform=ax.get_xaxis_transform(), ha='center', va='top',
                    fontsize=fs, color='#52514e')
    if lap: ax.axvline(LAP_S, color='#d93a37', lw=.8, ls='--', zorder=1)
    ax.set_xlim(0, L)


S_LABEL = '트랙 위치 s (m, 구간 1 시작 = 0, 빨간 점선 = 랩 선)'
