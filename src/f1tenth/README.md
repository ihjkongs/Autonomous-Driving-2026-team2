# The F1TENTH Gym environment

> **2026-12-08 현재 실차 비교 기준은 모델26입니다.** 상한8로 주행한 기존 `exit_release`의 제어를 그대로 보존하고 새 모델 번호로 등록했습니다. 직선 가속3↔6 후보는 모델27이며 기준 모델을 대체하지 않습니다. 새 신경망 학습은 없었습니다. 모델26의 실제 주행에는 한 차례 접촉이 보고되었습니다.
>
> [26/27 구분과 Jetson 주행 방법](../../docs/model26_model27_field_guide.txt) · [정식 비교 모델 목록](../../configs/driving_models.json)


## 현재 학습 모델 목록 — 2026-12-02

`results/imitation/`의 번호가 붙은 학습 실험은 **총 8개**다.
각 폴더의 중간 체크포인트와 `actor.pt`를 배포 형식으로 내보낸
`driving_policy.ts`는 같은 실험의 저장본으로 구분한다.
Pure Pursuit 전문가와 레이스라인 경로 파일은 이 신경망 모델 개수에 포함하지 않는다.

| 번호 | 특징 | 최고 목표속도 | 라이다 처리 | 관리상 역할 / 실차 사용 |
| --- | --- | --- | --- | --- |
| 1 | 최초 BC, MLP | 4m/s | 1080개 × 1프레임 | 초기 실험 기록 |
| 2 | 전문가 데이터 검증 후 BC, MLP | 4m/s | 1080개 × 1프레임 | 과거 실차 비교 자료; 2026-11-10 사용 |
| 3 | 시간 이력을 추가한 BC, MLP | 6m/s | 1080개 × 4프레임 | 중간 실험 기록 |
| 4 | 6m/s MLP 보강 실험 | 6m/s | 1080개 × 4프레임 | 중간 실험 기록 |
| 5 | 넓은 맵 중심선 전문가, CNN + DAgger; 18개 학습·5개 별도 검증 | 6m/s | 프레임당 1080→270개, 4프레임 | 실차 비교 기준; 2026-11-12·11-25 사용 |
| 6 | 좁은 맵 레이스라인 전문가(횡가속도 4), CNN + DAgger; 480개 학습·100개 별도 검증 | 6m/s | 프레임당 1080→270개, 4프레임 | 좁은 맵 비교 기준; 2026-11-26 실차 충돌 기록 |
| 7 | 좁은 맵 레이스라인 전문가(횡가속도 5.3), CNN + DAgger; 480개 학습·100개 별도 검증 | 6m/s | 프레임당 1080→270개, 4프레임 | 범용 비교 후보; 2026-11-26 실차 충돌 기록 |
| 8 | 퀄리파잉 전용, 모델 7에서 BC 전이학습; DAgger 후보와 비교 후 BC 체크포인트 선택 | 6m/s | 프레임당 1080→270개, 4프레임 | 복원 지도에서 검증; 실차 미검증 |

5·6·7·8번은 각 시점의 인접한 거리값 4개를 평균해 270개로 줄인다.
서로 다른 시점의 4프레임은 시간 순서대로 유지한다. 최고 목표속도는
학습 시 허용한 상한이며, 모든 코너에서 그 속도로 달린다는 뜻은 아니다.

6번의 최종 시뮬레이션 평가에서는 전체 580개 맵의 2,320회 시험 중
2,318회가 3바퀴 연속 완주했고 2회 충돌했다. 그중 학습과 모델 선택에서
제외한 100개 맵의 400회 시험은 모두 완주했다. 실차 사용 날짜는
사용자 확인 기록이며, 모든 조건의 주행 성능을 보장하는 표시는 아니다.

1~4번은 과거 실험 참고 자료, 5번은 실차 비교 기준, 6번은 좁은 맵 비교 기준, 7번은 범용 비교 후보, 8번은 퀄리파잉 전용 후보로
관리한다. 기존 폴더명과 파일 위치는 유지한다.
로컬 `agent.yaml`의 기본 선택은 여전히 `algo_idx: 2`다.
5·6·7·8번은 `policy_file`로 배포 파일을 명시할 수 있으며, 최신 번호가 자동으로
선택되는 구조는 아니다. 현재 Jetson에서 실행 중인 모델은 별도 확인이 필요하다.

폴더명·배포 파일·해시·Git 포함 여부는 [모델 목록](../../reports/model_inventory_20261126.json),
6번의 세부 결과는 [학습 보고서](../../reports/model6_raceline_training_20261125.json)에 기록했다.

7번의 최종 시뮬레이션 평가는 2,320회 중 2,315회 완주, 5회 충돌이다.
신경망 학습과 체크포인트 선택에는 검증용 100개 맵을 사용하지 않았다.
단, 전문가 횡가속도 값을 고르는 과정에서는 전체 580개 맵의 결과를 확인했으므로
이 100개 맵은 전문가 설정까지 포함한 완전히 미사용한 시험 집합은 아니다.
[7번 학습 결과](../../reports/model7_raceline_lat5p3_training_20261126.json)에
6번과의 동일 조건 비교 및 배포 파일 해시를 기록했다.

### 모델 8 — 복원한 퀄리파잉 지도 전용

`8_bc_cnn_qualifying_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts`
파일에 라이다 전처리와 신경망이 함께 들어 있다. 지도·위치·Pure Pursuit·왼쪽 보정은
추론에 사용하지 않는다. 모델 7 가중치에서 시작해 새 전문가 데이터로 전체를 학습했다.
폴더명의 `dagger`는 비교 실험 과정을 뜻하며, 선택된 최종 가중치는 추가 DAgger 전의
BC 체크포인트(stage 0)다. DAgger 후보 3개도 완주했으나 개발 조건에서 더 느렸다.

64개 전문가 검증 조건이 모두 3바퀴를 완주한 기준 경로를 정답으로 사용했다.
정적 레이스라인 최적화 후보는 형상 검사에 통과했지만 추종 시험에서 충돌해 채택하지 않았다.
최종 배포 파일은 학습/선택과 다른 조건 40개 × 5바퀴에서 충돌 없이 완주했고,
평균 랩타임은 18.292초였다. 별도 위치 ±0.08m·방향 ±0.06rad 시험도
20개 × 5바퀴를 모두 완주했으며 평균 18.313초였다. 모두 같은 복원 지도에서의
시뮬레이션 결과이며, 실차 성능이나 미지의 트랙에 대한 보장은 아니다.

[모델 8 검증 보고서](../../reports/model8_qualifying_training_20261201.json),
[트랙·전문가 선택 근거](../../reports/qualifying_track_and_expert_20261201.json),
[주행 궤적 그림](../../reports/figures/model8_qualifying_20261201.png)을 참고한다.
실차의 `vesc.yaml`과 기본 모델 선택은 이번 학습에서 변경하지 않았다.

재현 시 `prepare_qualifying_track.py`로 트랙을 만들고,
`train_qualifying_policy.py --experiment configs/experiment_qualifying_selected_6mps.yaml
--output results/imitation/qualifying_reproduction`으로 별도 디렉터리에 학습한다.
이 학습은 같은 지도에서 서로 다른 episode seed로 학습·선택·최종 평가를 구분한다.

### Jetson에서 모델 6·7 비교하기

두 모델의 `sim2real/driving_policy.ts`와 `deployment.json`은 Git에 포함한다.
Jetson에서 같은 커밋을 받으면 모델 파일을 따로 복사할 필요가 없다.
학습 데이터, 중간 체크포인트, 영상과 생성된 전문가 경로는 계속 로컬 산출물로
관리한다. 실차 추론에는 지도나 전문가 경로 파일이 필요하지 않다.
`deployment.json`에는 파일 SHA256, 입력 형식과 시뮬레이션 실패 횟수가 있다.

Jetson의 기존 프로젝트에서 먼저 변경 상태를 확인하고 동기화한다.
로컬 변경이 있으면 해당 내용을 확인한 뒤 병합하며, 캘리브레이션 파일을
강제로 초기화하지 않는다.

```bash
cd ~/Autonomous-Driving-2026-team2
git status --short --branch
git pull --ff-only origin main
source install/setup.bash
source ~/venv/torch210/bin/activate
colcon build --symlink-install --packages-select f1tenth_stack
source install/setup.bash
```

모델 6의 예측을 먼저 확인한다. `policy_file`을 명시하면 기본 `algo_idx`보다
우선하며, 파일 안의 메타데이터에 따라 라이다 4프레임을 구성한다.

```bash
ros2 launch f1tenth_stack bringup_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  agent_python:=/home/team2/venv/torch210/bin/python \
  policy_file:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth/results/imitation/6_bc_cnn_raceline_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts \
  vesc_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml \
  speed_limit:=3.0 max_acceleration:=2.0 max_deceleration:=3.0 \
  dry_run:=true
```

위 실행을 `Ctrl+C`로 종료하고 모델 7도 같은 조건으로 확인한다.

```bash
ros2 launch f1tenth_stack bringup_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  agent_python:=/home/team2/venv/torch210/bin/python \
  policy_file:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth/results/imitation/7_bc_cnn_raceline_lat5p3_6mps_dagger_avgpool4_270pts_4frames/sim2real/driving_policy.ts \
  vesc_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml \
  speed_limit:=3.0 max_acceleration:=2.0 max_deceleration:=3.0 \
  dry_run:=true
```

실제 주행 때는 사용할 모델의 명령에서 `dry_run:=false`로 바꾼다.
두 모델을 같은 캘리브레이션, 속도 상한, 명령 가감속 제한으로 비교하고,
모델을 바꿀 때는 이전 launch를 먼저 종료한다. 첫 비교의 속도 상한은
3m/s이며, 이후 변경할 때도 두 모델에 같은 값을 적용한다.
최고속도 6m/s는 학습 출력 상한이고, 위 `speed_limit`은 실차 실행 상한이다.

This is the repository of the F1TENTH Gym environment.

You can find the original [documentation](https://f1tenth-gym.readthedocs.io/en/latest/) of the environment here.

> Original author: *Hongrui Zheng*

> Author: *Hyeokjin Kwon, Geunje Cheon, Junseok Kim*

<!-- ## Install Docker
If you are not using Ubuntu 18.04, you have to use Docker to install Ubuntu 18.04.
If you are, skip this section.

1. Update
```bash
sudo apt update
sudo apt install apt-transport-https ca-certificates curl gnupg-agent software-properties-common
```

2. Repository key
```
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo apt-key add -
```

3. Add apt-repository
```
sudo add-apt-repository "deb [arch=amd64] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable"
```

4. Install recent Docker
```
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io
```

5. Check docker system
```
sudo systemctl status docker

# ● docker.service - Docker Application Container Engine
#      Loaded: loaded (/lib/systemd/system/docker.service; enabled; vendor preset>
#      Active: active (running) since Sat 2024-05-25 18:21:35 KST; 3min 23s ago
# TriggeredBy: ● docker.socket
#        Docs: https://docs.docker.com
# ...
```

6. Make Super USER to not use sudo every time
```
sudo usermod -aG docker $USER
```
- After this, you should relogin.

7. Check example container
```
docker container run hello-world -->
<!-- ``` -->


## Quickstart
### Prepared local simulation environment (Python 3.8)

On this computer, activate the prepared environment and enter the simulation directory:

```bash
source ~/venv/torch210/bin/activate
cd /home/jiwon/projects/Autonomous-Driving-2026-team2/src/f1tenth
```

The environment uses PyTorch 2.1.0+cu118 and the local simulator installed in editable
mode. CUDA computation on the RTX 3050, simulator reset and stepping, and RGB
rendering have been verified. The virtual environment also provides `ffmpeg` using
the executable bundled with `imageio-ffmpeg`.

To reinstall the simulation dependencies into a Python 3.8 environment that already
has PyTorch 2.1 installed, run from `src/f1tenth`:

```bash
python -m pip install -r requirements-sim-py38.txt
python -m pip check
```

This file preserves Gymnasium 0.29.1 and MoviePy 1.0.3, which match the existing
wrapper and video APIs. ROS 2 and Jetson deployment require separate setup.
BC can run independently of the unfinished PPO/SAC exercises. The shared RL network
placeholders raise `NotImplementedError` when used; the RL agents still need their
exercise implementations. `AgentBase` is unchanged. BC collection converts expert
speed into the wrapper's `[-1, 1]` range using both speed limits, and uses the configured
wheelbase. Evaluation distinguishes completed laps from timeouts. The BC buffer
samples the actual dataset length, including when cached data has a different size
from `--total_steps`.

To start BC training from this directory:

```bash
python main_il.py --name imitation --algo_idx 1 --device gpu
```

A short integration run verified expert collection, two GPU training updates,
evaluation, and checkpoint/model saving. This verifies execution, not driving quality.

We recommend installing the simulation inside a virtualenv. You can install the environment by running:

```bash
cd [your-virtualenv-folder]
virtualenv F1tenth --python=python3.8
source [your-virtualenv-folder]/F1tenth/bin/activate
# pip install poetry
pip install --upgrade pip

cd [your-workspace-folder]
git clone https://github.com/rllab-snu/Autonomous-Driving-Student
cd installation
pip install -e .
cd [your-workspace-folder]
pip install -r requirements.txt
```

Then you can run a quick waypoint follow example by:
```bash
cd installation/examples
python3 waypoint_follow.py --render --map Spielberg
```

## Calibration
After you complete the calibration process on the real RC car, the next step is **to ensure that the configuration settings in your simulation environment match those of the physical RC car**.

This alignment is crucial because it allows the simulation to accurately replicate the behavior of the real car, ensuring that the virtual tests and scenarios you run will closely mirror what would happen in the real world.

```bash
# calculate current max steering radius
cd installation/examples
python3 run_in_circle.py --render
```

You can change ***max_steering*** in *'configs/task/f1tenth.yaml'*.

## Map
There are 2 ways to use maps: 
1. random generate maps 
2. use f1 tracks

### Random Generation
```bash
cd [your-workspace-folder]
cd installation/examples

# you need to use different seed to make different maps.
python3 random_trackgen.py --seed 123 --name your_map_name

# or you can generate with your own points
python3 random_trackgen.py --checkpoints test.csv
```

### F1 Tracks
Use downloaded f1 tracks.
```python
MAPS = ['Sochi', 'Spa', 'Nuerburgring', 'Monza', 'Melbourne', 'Austin', 
        'Silverstone', 'Sakhir', 'IMS', 'Budapest', 'Montreal', 'Sepang', 
        'Oschersleben', 'YasMarina', 'MoscowRaceway', 'Zandvoort', 'Catalunya', 
        'BrandsHatch', 'Shanghai', 'Hockenheim', 'SaoPaulo', 'Spielberg', 'MexicoCity']
```

## Training
### Imitation Learning

학습 실험은 `results/imitation/번호_설명/`으로 관리한다.
숫자는 실험 식별자이며, 순서대로 실행해야 하는 단계가 아니다.

| 번호 | 폴더 이름 | 역할 |
| --- | --- | --- |
| 1 | `1_bc_mlp_4mps_initial_1080pts_1frame` | 초기 BC 모델 |
| 2 | `2_bc_mlp_4mps_verified_1080pts_1frame_realtest_20261110` | 검증한 전문가 데이터로 학습한 모델 **(2026년 11월 10일 실차 주행 테스트 사용)** |
| 3 | `3_bc_mlp_6mps_temporal_1080pts_4frames` | 라이다 4프레임과 차량 응답 지연을 반영한 첫 6m/s 모델 — 실차 미사용 |
| 4 | `4_bc_mlp_6mps_temporal_refined_1080pts_4frames` | 3번에서 조향 오차 가중치를 조정하고 추가 학습 — 실차 미사용 |
| 5 | `5_bc_cnn_6mps_dagger_avgpool4_270pts` | CNN·복구 데이터 보강, 프레임별 270개 사용 — **2026-11-12 실차 시험 사용** ([작업 일지](../../reports/2026-11-12_sim2real_worklog.md)) |

`realtest_20261110`은 **2026년 11월 10일 실차 주행 테스트에서 사용한 모델**이라는 뜻이다.
학습 날짜나 모든 조건의 무충돌 검증 완료를 뜻하지 않는다.

`1080pts`는 **각 프레임에서 1,080개 거리값을 축소 없이 사용**한다는 뜻이다.
`1frame`은 한 시각의 스캔, `4frames`는 최근 네 시각의 스캔을 각각 유지한다는 뜻이다.
따라서 1·2번은 총 1,080개, 3·4번은 총 4,320개를 입력하며 공간 평균을 사용하지 않는다.

`bc`는 학습 방법, `mlp`·`cnn`은 모델 구조, `4mps`·`6mps`는 목표 속도 상한이다.
`temporal`은 연속 라이다 입력, `dagger`는 모델이 방문한 상태의 전문가 정답을 보강하는 방식을 뜻한다.
`avgpool4_270pts`는 각 시각의 1,080개 거리값을 이웃한 방향 4개씩 평균하여 270개로 줄인다는 뜻이다.
시간상 4프레임을 평균하는 것이 아니다. 최근 4프레임은 따로 유지하며, 이 평균 처리는 모델 파일 내부에 포함된다.
5번도 모방학습이므로 같은 `imitation/` 안에 둔다.

`--algo_idx 2`는 새 이름의 2번 폴더를 찾는다. ROS도 번호로 선택하며,
선택 폴더에 `sim2real/driving_policy.ts`가 있으면 단일 파일 실행기를 사용한다.
예전 숫자 폴더도 지원하되, 같은 번호의 폴더가 두 개 있으면 잘못된 선택을 막기 위해 오류를 낸다.
기본 실행 모델은 여전히 2번이다. 기존 Jetson 폴더는 원격에서 변경하지 않았다.
새 BC 실험에는 사용하지 않은 번호와 `--run-label`을 지정할 수 있다.
예: `--algo_idx 6 --run-label bc_mlp_4mps_new`.
학습 출력은 기본적으로 Git에서 무시한다. 2번의 배포 파일과 5번의 최종 `driving_policy.ts`만 추적 예외로 포함한다.
당시 경로가 들어 있는 원본 백업·로그는 보존하며 [이동 기록](../../reports/experiment_directory_migration_20261112.json)으로 현재 위치를 찾는다.

The expert is Pure Pursuit. Its shared configuration is `configs/expert.yaml`.
See [전문가 랩타임 최적화 보고서](expert_optimization_report.md) for the current results,
and [전문가 수정 및 검증 보고서](expert_repair_report.md) for the initial diagnosis,
23-track completion results, and video locations.

Validate the expert without training (use the prepared environment above):

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python validate_expert.py \
  --seeds 1 124 7 42 2026 2027 31415 --workers 6 \
  --step-mode native --max-steps 20000
```

`native` uses the same physics, speed conversion, steering bounds and collision
checks as the training wrapper; progress is measured on the dense centerline
polyline instead of repeatedly minimizing distance to its spline. Use
`--step-mode wrapper` to run through the training wrapper directly.

Collect complete, collision-free laps for all 23 tracks, without training:

```bash
python collect_expert.py --output expert_data_verified.pkl --seed 73
```

Collection finishes a full round of all tracks, so `--total-steps` is a minimum,
not an exact sample count. Existing output files are never overwritten.
Each sample is associated with a track and lap through the metadata's episode
index ranges. The loader rejects old data or data collected with a different
controller, vehicle configuration, or physics integrator. The original
`expert_data.pkl` is retained and is no longer loaded automatically.

After reviewing the expert results, train a new run with:

```bash
python main_il.py --name imitation --algo_idx 6 --run-label bc_mlp_4mps_new --expert_data expert_data_verified.pkl
```

Training defaults to 5,000 minibatch updates (not 5,000 full dataset passes),
with fixed-start evaluations every 1,000 updates. Selection uses 92 episodes
(23 tracks, grid/random starts, seeds 17/19),
completion rate first and completed-lap time second. The policy receives only
one LiDAR scan; track pose is used by the evaluator to score progress.
Use a fresh `--algo_idx` for each run; existing selected models are protected.

```bash
python main_il.py --name imitation --algo_idx 6 --run-label bc_mlp_4mps_new --epochs 5000 \
  --eval_interval 1000 --eval_workers 6 --device gpu

# Separate evaluation: grid/random starts with five separate seeds.
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python evaluate_policy.py \
  --run results/imitation/2_bc_mlp_4mps_verified_1080pts_1frame_realtest_20261110 --output results/imitation/2_bc_mlp_4mps_verified_1080pts_1frame_realtest_20261110/evaluation_again \
  --seeds 11 53 2718 2028 65537 --workers 6 --video-seed 53
```

See [라이다 신경망 학습 결과](imitation_training_report.md) for experiment 2.

### 2026-11-12: 실차 측정 없이 진행하는 6m/s 실험

`configs/experiment_6mps.yaml`은 별도 선택하는 시뮬레이션 실험이다.
기존 4m/s 기본 설정과 Jetson의 모델 2번을 덮어쓰지 않는다.
최고 목표 속도는 6m/s이며, 코너에서는 경로 곡률과 제동거리를 고려해
미리 감속한다. 실차 가감속 성능을 측정한 결과로 간주하면 안 된다.

실험에는 목표 속도 변화 제한(가속 2, 감속 3m/s²), 명령 전달 지연,
목표 속도에 대한 1차 응답, 서로 다른 가속·제동 한계가 포함된다.
가속·감속 한계는 실제 차량의 속도 변화에 대한 가정이고, 목표 속도 변화
제한은 소프트웨어 명령 처리이므로 서로 구분한다.
기존 `a_max: 9.51`만 낮추는 방식과 달리 가속·제동 성능을 따로 설정한다.
전류·배터리·회생 손실·보호 정지·타이어 종방향 미끄러짐은 이 모델에 없다.
전류 제한 때문에 실제 차량이 정지하는 현상을 해결했다고 주장할 수 없다.

| 실험 파일 | 가속 한계 | 감속 한계 | 응답 시정수 | 지연 |
| --- | --- | --- | --- | --- |
| `experiment_6mps.yaml` | 2m/s² | 3m/s² | 0.25초 | 0.10초 |
| `experiment_6mps_stress.yaml` | 1.5m/s² | 2m/s² | 0.40초 | 0.20초 |
| `experiment_6mps_randomized.yaml` | 1.5–2.5m/s² | 2–3.5m/s² | 0.15–0.40초 | 0.05–0.20초 |

무작위 실험은 에피소드마다 값을 뽑고 실제 사용한 값을 메타데이터에 저장한다.
지연은 시뮬레이션 시간 간격 0.025초 단위로 올림한다.
이 범위는 실측으로 식별한 신뢰구간이 아닌 가정한 시험 범위다.

모델 입력은 라이다 4프레임(4×1080=4320개 값), 과거→현재 순서다.
프레임 간격은 0.025초, 처음과 마지막 프레임 간격은 0.075초다.
초기화 시 첫 프레임으로 채우고, 에피소드 사이의 기록은 섞지 않는다.
위치·트랙 이름·실제 속도는 신경망 입력에 넣지 않는다.
전문가는 경로와 속도를 사용해 정답을 만든다.
시간 정보를 추가해도 모든 환경에서 속도가 유일하게 추정된다는 보장은 없다.

아래 명령은 `src/f1tenth`에서 준비된 가상환경으로 실행한다.
출력 경로가 이미 존재하면 다른 이름을 사용한다.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 SDL_VIDEODRIVER=dummy

# 전문가: 각 조건에서 23트랙 × 2시작 방식 × 2시드 검증.
python validate_expert.py --experiment configs/experiment_6mps.yaml \
  --seeds 17 19 --workers 6 --step-mode native --max-steps 20000
python validate_expert.py --experiment configs/experiment_6mps_stress.yaml \
  --seeds 53 2718 --workers 6 --step-mode native --max-steps 20000
python validate_expert.py --experiment configs/experiment_6mps_randomized.yaml \
  --seeds 11 65537 --workers 6 --step-mode native --max-steps 20000

# 전체 트랙을 한 묶음씩 끝내므로 최종 샘플 수는 100000보다 클 수 있다.
python collect_expert.py --experiment configs/experiment_6mps_randomized.yaml \
  --step-mode native --output expert_data_6mps_randomized_strict_20261112.pkl \
  --total-steps 100000 --seed 73

# 새 실험 번호를 사용. 기존 데이터는 새 소스 서명과 호환되지 않는다.
python main_il.py --experiment configs/experiment_6mps_randomized.yaml \
  --algo_idx 5 --expert_data expert_data_6mps_randomized_strict_20261112.pkl \
  --epochs 5000 --eval_interval 1000 --eval_workers 6 --device gpu

python evaluate_policy.py --run results/imitation/4_bc_mlp_6mps_temporal_refined_1080pts_4frames \
  --output results/imitation/4_bc_mlp_6mps_temporal_refined_1080pts_4frames/evaluation_strict_independent_again_20261112 \
  --seeds 53 2718 2028 --workers 6

# 기존 rosbag에서 추출한 CSV를 사용한 제동·회생 재분석.
python analyze_braking.py --recordings-parent /home/jiwon/projects \
  --output ../../reports/braking_review_20261112.json
```

`native` 수집은 동일한 물리·명령 변환·라이다 이력을 사용하고,
진행 거리를 중심선 폴리라인으로 계산한다. 보상과 스플라인 좌표 최적화는 생략한다.
통합 테스트에서 wrapper 수집과 관측·정답 배열이 동일한지 확인한다.
정상 완주한 에피소드만 저장하며 기존 데이터 파일은 덮어쓰지 않는다.

새 실험의 모델은 기존 ROS 노드의 1080개 입력과 호환되지 않는다.
현재 Jetson용 모델로 교체하려면 시간 이력 처리·정규화·속도 범위까지
맞춰야 하므로 이 실험만으로 실차 배포가 완료되는 것은 아니다.
전문가 완주율과 신경망 완주율은 별도로 확인한다.
23개 트랙을 모두 학습에 사용한 평가는 처음 보는 트랙에 대한 일반화 검증이 아니다.

진행 결과는 [전체 실험 기록](../../reports/sim6mps_20261112.json),
[기존 rosbag 제동 분석](../../reports/braking_review_20261112.json),
[실험 결과 그림](../../reports/figures/sim6mps_20261112.png)에 저장한다.
보고서는 `python summarize_sim6mps.py --runs 3 4`로 다시 생성할 수 있다.

기본 5,000회 학습(실험 3)은 선택 평가에서 32/92회 완주했다.
추가 학습은 별도 실험 4에서 실험 3의 선택된 가중치와 Adam 상태를 이어받고,
정규화와 데이터 서명이 같은지 확인한다. 조향 오차 가중치를 3으로 높이므로
두 실험의 학습 손실 숫자는 직접 비교하면 안 된다. 주행 완주율로 비교한다.
새 실험 번호를 사용하며 이전 실험의 가중치는 덮어쓰지 않는다.

실험 4의 실행 설정은 `--resume-from results/imitation/3_bc_mlp_6mps_temporal_1080pts_4frames`,
`--steering-loss-weight 3`, `--epochs 10000`, `--eval_interval 2500`이었다.
이 실행은 아래 충돌 판정 수정 이전의 데이터 서명을 사용했다.
현재 코드로 새 학습을 시작할 때는 위의 strict 데이터와 새로운 실험 번호를 사용한다.
이전 서명의 데이터를 강제로 최신 서명으로 바꾸면 안 된다.

추가 학습의 `best_update`는 해당 실험 안에서의 학습 횟수이며,
`0`이면 이전 실험의 선택 모델이 유지됐다는 뜻이다.

추가 분석에서 시뮬레이터 충돌 판정도 수정했다.
기존에는 벽이 차체 안으로 들어와 TTC가 음수가 되면 충돌을 놓칠 수 있었고,
벽까지의 차체 경계 계산에 실제 차체 길이 0.57m 대신 축간거리 0.35m를 썼다.
이제 차체 내부의 장애물은 정지 상태에서도 충돌로 판정하고,
각 차량의 길이·너비·라이다 위치로 경계를 계산한다.
접근 중인 벽의 TTC 판정 시간은 적어도 한 시뮬레이션 스텝을 포함한다.
이 판정은 여전히 라이다와 TTC를 사용하며 완전한 연속 차체 충돌 해석은 아니다.

수정 후 nominal/stress/randomized 전문가 검증을 각각 92회 다시 수행해
276/276회 완주했다. `strict`라는 이름이 붙은 결과가 수정 후의 판정이다.
학습 중 선택 평가 86/92회는 수정 전 판정의 결과이며,
현재 성능은 실험 4의 `evaluation_strict_independent_20261112` 결과로 판단한다.

전문가 데이터도 수정된 판정으로 46랩을 다시 수집했다.
[데이터 대조 기록](../../reports/sim6mps_dataset_equivalence_20261112.json)은
이전 데이터와 수정 후 데이터의 관측·정답 배열 및 SHA256을 비교한다.
데이터 서명은 바뀌어도 실제 학습 배열이 같을 수 있다.
기존 학습 기록은 보존하고 수정 후 별도 평가로 모델을 재검증한다.

[실패 구간 비교](../../reports/policy_failure_diagnostics_strict_20261112.json)는
학습 모델만으로 운전하면서 같은 상태에서 전문가가 요구한 명령을 비교한 결과다.
전문가 명령은 차량 제어에 개입하지 않는다.
기존 단일 차량 reset은 중심선에서 시작하므로, 이번 데이터에는
의도적으로 옆으로 밀리거나 방향이 틀어진 상태의 복귀 사례가 충분히 보장되지 않는다.
이탈 상태의 복구 데이터 보강은 다음 개선 대상으로 남는다.

최종 수정 판정으로 수행한 별도 평가는 **133/138회 완주(96.38%), 5회 충돌**이었다.
전문가가 완주했다고 학습 모델도 완벽하게 주행하는 것은 아니다.
이 실험의 모델 4는 실차용으로 교체하지 않았으며, 현재 Jetson 모델 2와 설정은 유지한다.
시뮬레이션·수집 동등성·학습 재개·충돌 판정 관련 테스트는 29개 통과했다.

The neural network must be evaluated separately after training. Expert completion
does not itself establish learned-policy completion. These evaluations use tracks
present in the training dataset and do not measure unseen-track generalization.


### 모델 단독 주행을 위한 복구 학습과 미학습 트랙 평가 (2026-11-12)

이전 MLP 모델의 충돌을 줄이기 위해 `train_recovery.py`에서 새 CNN을 처음부터 학습한다.
입력은 오래된 순서대로 나열한 라이다 4프레임(1080 × 4)이며,
위치·지도 이름·중심선·전문가 명령을 모델에 넣지 않는다.
차량의 지연과 가감속 한계를 에피소드마다 바꾸는 6 m/s 실험 환경을 사용한다.
6 m/s는 직선에서 허용하는 목표 속도 상한이며 모든 코너에서 유지할 속도가 아니다.

23개 트랙 중 18개에서만 학습한다. Spa, Sakhir, Sepang, MoscowRaceway,
Spielberg는 학습 데이터·복구 수집·체크포인트 선택에서 모두 제외한다.
정규화도 전체 트랙의 평균·분산 대신 모델 내부의 고정된 물리 단위 변환을 사용한다.
처음 학습하는 사례는 126,456개이며 좌우 반전과 작은 라이다 잡음을 추가한다.

완벽한 전문가 주행만 복사하면 모델이 스스로 벗어난 상태의 복구 방법을 배우기 어렵다.
그래서 `utils/recovery_collection.py`는 시작 위치를 좌우 0.25 m,
방향을 0.10 rad 범위에서 흔들고 모델이 방문한 상태에서 전문가 정답을 추가 수집한다.
수집 중에는 초기 안정화·확률적 전문가 개입·이탈 시 개입이 있지만,
평가에서는 이 전문가를 호출하거나 조작을 대신하지 않는다.
일부 수집이 실패해도 실패를 완주로 기록하지 않고, 그 이전의 복구 학습 사례로 구분한다.

기본 학습 8,000회 뒤 4,000회씩 세 차례 보강했다.
개발 평가는 18개 학습 트랙의 두 시작 방식에서 실시한다.
완주율을 먼저 비교하고 동률일 때 랩타임을 비교해 두 번째 보강 모델을 선택했다.
선택된 모델은 기본 사례와 복구 사례 90,268개를 사용했다.
마지막 보강까지 수집한 총 131,066개 전체를 선택 모델이 사용한 것은 아니다.
고정한 모델은 별도 시작 시드로 평가하며, 새로 만든 세 트랙도 평가 전용이다.

| 검증 | 모델 단독 완주 | 충돌 |
| --- | ---: | ---: |
| 기존 23개 트랙 × 두 시작 방식 × 세 시드 | 138/138회 | 0 |
| 위 결과 중 학습에서 제외한 5개 트랙 | 30/30회 | 0 |
| 새 형상의 3개 트랙 × 두 시작 방식 × 두 시드 | 12/12회 | 0 |
| 내보낸 파일: 23개 트랙 × 두 시작 방식, 각각 연속 3바퀴 | 46/46회, 총 138바퀴 | 0 |

개발 평가를 제외한 총 196회 시험을 모두 통과했다.
연속 3바퀴 시험은 차량 상태와 라이다 이력을 매 바퀴 초기화하지 않는다.
평가는 CPU에서 수행했고, 내보낸 파일은 별도로 CPU/CUDA 출력도 대조했다.
최고 관측 속도는 약 5.99 m/s였다. 이전 MLP의 133/138회와는 시드와
학습·평가 절차가 달라 동일 조건의 랩타임 비교로 해석하지 않는다.
자세한 판정·에피소드·파일 해시는 [검증 기록](../../reports/recovery_policy_20261112.json)을 참조한다.

학습과 모델 선택을 다시 실행하려면 `src/f1tenth`에서 실행한다.
새 출력 디렉터리를 지정해야 기존 기록을 덮어쓰지 않는다.

```bash
python train_recovery.py --output results/imitation/7_bc_cnn_6mps_dagger_new \
  --initial-updates 8000 --round-updates 4000 --rounds 3 --workers 6
python export_driving_policy.py --run results/imitation/7_bc_cnn_6mps_dagger_new
python evaluate_policy.py --run results/imitation/7_bc_cnn_6mps_dagger_new \
  --output results/imitation/7_bc_cnn_6mps_dagger_new/check_3laps \
  --standalone --laps 3 --seeds 18419 --workers 6
```

배포용 파일은 `results/imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts`다.
CNN 가중치, 입력 전처리, 조향(rad)·목표 속도(m/s) 출력 변환, 입력 규격을 담는다.
실행 시에는 차체를 제어하는 ROS/VESC 소프트웨어와 차량 보정값은 필요하지만,
이 모델을 위해 트랙별 YAML·전문가 경로·별도 정규화 pickle을 복사할 필요는 없다.
이 최종 파일은 `.gitignore` 예외로 Git에 포함한다. 코드와 함께 커밋·푸시한 후
Jetson에서 `git pull`하면 같은 모델 파일을 받으므로 별도 `scp` 전달이 필요 없다.
중간 체크포인트·학습 데이터·5번의 Python pickle 모델은 계속 Git에서 제외한다.

ROS 실행기는 `policy_file:=/절대경로/driving_policy.ts` 인자로 새 파일을 선택한다.
Jetson 프로젝트 위치가 기존과 같다면 다음 경로를 지정한다.

```text
policy_file:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth/results/imitation/5_bc_cnn_6mps_dagger_avgpool4_270pts/sim2real/driving_policy.ts
```

연속 스캔을 쌓고 스캔이 끊기면 이력을 초기화한다.
기본 모델 2, `dry_run` 기본값, 속도 상한, 가감속 제한, watchdog은 유지한다.
자동으로 Jetson에 배포하거나 실차 주행을 시작하지 않는다.
시뮬레이션의 응답 지연·감속 범위는 실측 보정값이 아니며,
전류 보호·배터리 회생 한계까지 검증한 결과도 아니다.
미학습 트랙 시험은 일반화의 근거이지만 모든 가능한 트랙의 무충돌 보장은 아니다.

Original course command:
```bash
python3 main_il.py --name imitation --algo_idx 1 --wandb  # --save_video or --live_video
```


### Reinforcement Learning
You can train your own models using RL algorithms : PPO, SAC.
```bash
python3 main_rl.py --algo ppo --name MYPPO --algo_idx 1 --wandb # --save_video or --live_video
```

### Test
You can test your model with evaluation code.
```bash
python3 main_rl.py --test --algo ppo --name MYPPO --algo_idx 1 --model_num 10000 # --save_video or --live_video
```

### Visualize
You can visualize your model's performance with loggers.
```python
def main():
        ...

        item_list = ['score']   # or other metrics
        algo_list.append({
        'name': 'ppo',
        'logs': [f'results/MYPPO/{i}' for i in range(1,4)]
        })
        algo_list.append({
        'name': 'sac',
        'logs': [f'results/MYSAC/{i}' for i in range(1,4)]
        })

        ...
```
```bash
python3 visualize.py
```

## Leaderboard
After finish your model, you can check success ratio and laptimes using your best model for sim2real.
```bash
python3 leaderboard.py --algo_name MYPPO --algo_idx 1 # --save_video or --live_video
```

## Jetson SSH 자율주행 시작·정지 키 (2026-12-01)

`f1tenth_stack`의 자율주행은 이제 기본적으로 키 입력을 기다린다.
기존 bringup 명령에서 모델·속도·게인 설정은 그대로 사용하며,
`keyboard_control:=true`로 이 동작을 명시할 수 있다.
모델 로딩이 끝나면 런치 로그에 `Waiting for keyboard`가 표시된다.

다른 Jetson SSH 터미널에서 아래 프로그램을 실행하고, 해당 창에 포커스를 둔다.

```bash
cd ~/Autonomous-Driving-2026-team2
source install/setup.bash
ros2 run f1tenth_stack agent_keyboard
```

- `l`: 자율주행 시작/재시작. Enter를 누를 필요가 없다.
- `s`: 자율주행 정지. 일반 감속 제한을 우회해 속도 0 명령을 보낸다.
- `Ctrl+C`: 키 입력 프로그램 종료. 종료/연결 단절로 heartbeat가 끊겨도
  자율주행 노드는 기본 0.5초 timeout 이후 정지한다. 재연결만으로 재출발하지 않는다.

런치 터미널의 `Autonomous drive enabled by l` 로그로 시작 수신을 확인한다.
노드가 준비되기 전에 누른 `l`은 예약되지 않으므로, 로딩 후 다시 누른다.
모델·학습 파일과 VESC 캘리브레이션 값은 이 기능으로 변경되지 않는다.
`dry_run:=true`에서는 키 입력을 받아도 차량 명령을 발행하지 않는다.
이 기능은 자율주행 `/drive` 출력을 제어한다. 더 높은 우선순위의 수동
`/teleop` 명령은 기존 mux 설정을 따르며, 속도 0 명령이 물리적 즉시 정지를 뜻하지는 않는다.
로스백에는 `/agent/control`을 추가하면 시작·정지와 heartbeat를 함께 기록할 수 있다.

키 입력 없이 자동 출발하는 이전 동작이 필요한 경우에만
`keyboard_control:=false`를 명시한다.

### 예선 통로용 왼쪽 회전 보정 (옵션, 2026-12-01)

모델을 재학습하지 않고 현재 라이다와 모델 출력에 조건부 보정을 적용한다.
기본값은 `left_turn_assist: false`이며, 시험할 때만 기존 bringup 명령에
`left_turn_assist:=true`를 추가한다. 모델 파일과 VESC 게인은 바뀌지 않는다.

다음 조건이 3프레임 연속 관측되면 보정을 시작한다.

- 정면 ±10도 거리의 25백분위가 1.5m 이상, 75백분위가 2.6m 이하.
- 왼쪽 85~95도 거리의 25백분위가 3m 이상.
- 모델의 왼쪽 조향이 0.2rad 이하. 이미 강하게 좌회전 중이면 개입하지 않는다.

보정 중에는 조향을 왼쪽 **0.45rad**, 목표 속도를 **최대 0.8m/s**로 한다.
정면이 넓게 열리는 상태가 연속 관측되고 최소 유지 시간 0.4초가 지나면
모델로 제어를 돌려준다. 같은 통로에서 바로 재개입하지 않도록 이탈 확인을 거친다.
보정 중 정면이 매우 가까워지거나(10백분위 0.4m 미만) 3초 안에 회전을
완료하지 못하면 속도 0 명령을 보낸다. `s` 후 `l`로 보정 상태를 초기화할 수 있다.

주요 실행 옵션은 `left_assist_steer`, `left_assist_speed`,
`left_assist_front_min_distance`, `left_assist_front_distance`,
`left_assist_left_distance`, `left_assist_model_steer_max`이며 단위는 rad, m/s, m이다.
일반 가감속 제한은 계속 적용되고, 보정 실패 정지는 제한을 우회한다.
원래 모델 출력은 `/agent/prediction`, 보정 및 제한 후 출력은
`/agent/command_preview`와 `/drive`에 기록된다. 로스백에
`/agent/assist_status`를 추가하면 `idle`, `turning`, `cooldown`, `blocked_*`
전환도 확인할 수 있다. 키보드 정지와 dry-run 동작은 유지된다.

이번 예선 실패 로스백에 맞춘 국소 규칙이다. 다른 왼쪽 개방 공간에서도
동작할 수 있으며, 통로의 전역 연결이나 차량의 통과 가능성을 계산하지 않는다.
기록 재생은 감지 시점과 출력만 검증한다. 보정 후 실제 경로와 완주는
별도의 저속 실차 확인이 필요하다.

### 2026-12-03: 모델 8의 실측 응답 비교와 보정 후보

두 정면 충돌 기록 drive_model8_limit3_20261203_154245,
drive_model8_limit3_retry_20261203_154744의 명령과 라이다 상대 이동을 비교했다.
/odom 방향은 명령에서 계산될 수 있으므로 실측 조향 피드백으로 사용하지 않았다.
라이다 정합 궤적은 최초 위치에 정렬한 국소 추정이며, 측량으로 검증한 절대 궤적이 아니다.

실차에서 기록된 **동일한 명령**을 기본 ST 시뮬레이터와 식별한 응답 모델에 입력했다.
첫 기록만 계수 선택에 사용하고, 두 번째 기록은 별도 검증에 썼다.
두 번째 기록의 회전속도 RMSE는 기본 시뮬레이터 0.3335rad/s,
식별 응답 모델 0.1736rad/s였다. 속도 RMSE는 각각 0.2416m/s, 0.1986m/s였다.
이는 응답 **재현 모델**의 개선이며 보정 후 실차 성능이 아니다.
국소 회전속도가 근접해도 전체 궤적에는 오차가 누적되므로 보고서에 위치·방향 오차도 기록한다.

f1tenth_stack/response_compensation.py에 보정 후보를 추가했다.
조향 크기·중심·제한된 미분 선행 보상과 속도 선형 보상을 사용한다.
조향 출력은 ±0.48rad, 추가 보정 폭은 ±0.12rad로 제한한다.
최종 속도 상한과 가감속 제한도 유지한다. 정지·watchdog는 보정을 우회하고 상태를 초기화한다.
물리적인 순수 지연을 완전히 없애는 제어기는 아니다. vesc.yaml과 모델 가중치는 수정하지 않았다.

새로 생성되는 라이다로 모델 8을 다시 실행한 폐루프 검증 결과는 다음과 같다.
각 조건은 출발 위치 4개에서 2바퀴 완주를 요구한다.

| 차량 응답 가정 | 보정 | 상한 | 2바퀴 완주 |
|---|---|---:|---:|
| 기존 시뮬레이터 | 끔 | 3m/s | 4/4 |
| 기존 시뮬레이터 | 끔 | 6m/s | 4/4 |
| 첫 기록에서 식별한 응답 | 끔 / 켬 | 3m/s | 각각 0/4 |
| 두 번째 기록에서 별도 식별한 응답 | 끔 / 켬 | 3m/s | 각각 0/4 |

보정은 동일 명령 응답 오차와 일부 시나리오의 진행 거리를 개선했지만,
완주 안정화에는 실패했다. 현재 프로필은 검증된 실차용 보정이 아니다.
식별 응답도 짧은 기록과 가정한 차량 치수에 의존한다.
회전반경·실제 조향각·조향 응답 측정이 필요하고, 지도·라이다 차이와 전방 정지도 별도 문제다.

기본값은 **보정 파일 없음 + shadow 모드**다.
다음 인자를 기존 런치에 추가하면 후보 명령만 별도 토픽에 계산한다.
차량 명령을 내보내지 않는 검사는 반드시 dry_run:=true를 사용한다.

~~~bash
response_compensation_file:=src/f1tenth_ros/f1tenth_stack/config/response_compensation_model8_20261203.json \
response_compensation_mode:=shadow \
speed_limit:=3.0 \
dry_run:=true
~~~

shadow는 보정 후보를 차량에 적용하지 않는다. dry_run:=false라면 **기존 보정 전 명령**은
차량으로 전달되므로 shadow를 정지 모드로 혼동하면 안 된다.
active는 후보를 실제 명령에 적용하는 실험 옵션이지만, 현재 후보는 폐루프 검증에서 충돌하여
사용을 권장하지 않는다. 프로필은 ERPM gain3350/offset0, servo gain1/offset0.512,
상한3 조건에서 만들었다. 캘리브레이션 변경이나 6m/s에 그대로 확대해서는 안 된다.

실차에서 이 후보를 시험할 경우 모델 8의 driving_policy.ts를 그대로 지정하고,
위 인자 중 response_compensation_mode:=active, dry_run:=false로 실행한다.
speed_limit:=3.0, enable_speed_limiter:=true, max_acceleration:=2.0,
max_deceleration:=3.0, left_turn_assist:=false, keyboard_control:=true를 함께 지정한다.
모델 가중치에 보정이 저장되는 것은 아니므로 다음 실행에도 프로필과 active 인자가 필요하다.
agent_keyboard의 l로 출발하고 s로 정지한다. 출발 전에 별도 SSH 창에서
ros2 bag record -a -o "$HOME/drive_model8_response_active_limit3_$(date +%Y%m%d_%H%M%S)"를
실행하면 원본·보정 전·보정 후 명령과 센서 기록을 함께 비교할 수 있다.
보정을 끄려면 런치를 종료하고 response_compensation_mode:=shadow로 다시 실행한다.
shadow에서도 dry_run:=false이면 기존 보정 전 명령으로 차량이 움직인다.

| 토픽 | 의미 |
|---|---|
| /agent/prediction | 원본 모델 출력 |
| /agent/nominal_command | 기존 보정·속도 제한 후, 응답 보상 전 명령 |
| /agent/compensated_candidate | 응답 보상 후보, shadow에서는 미적용 |
| /agent/command_preview | 현재 모드에서 실제 전달할 명령 |
| /drive, /ackermann_cmd | 주행 입력과 mux 통과 후 명령 |

프로젝트 루트에서, 시뮬레이터·NumPy·SciPy·PyTorch가 설치된 Python으로 재현한다.
원시 로스백에서 소형 측정 기록을 다시 추출하는 명령은 다음과 같다.

~~~bash
python src/f1tenth/extract_response_record.py \
  --bag /path/to/drive_model8_limit3_20261203_154245 \
  --registration-start 38.6 --output /tmp/response_train.npz
python src/f1tenth/extract_response_record.py \
  --bag /path/to/drive_model8_limit3_retry_20261203_154744 \
  --registration-start 86.1 --output /tmp/response_validation.npz
~~~

저장된 소형 측정 자료만으로 계수 선택과 비교를 재현할 수도 있다.

~~~bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/fit_response_compensation.py \
  --train-record reports/data/model8_response_20261203/train.npz \
  --validation-record reports/data/model8_response_20261203/validation.npz \
  --output /tmp/response_report.json \
  --profile-output /tmp/response_profile.json
python src/f1tenth/evaluate_response_compensation.py \
  --report /tmp/response_report.json --profile /tmp/response_profile.json \
  --output /tmp/response_closed_loop.json
~~~

원본 결과를 덮어쓸 때만 --overwrite를 사용한다. 폐루프 검증은 별도 실행하며
프로필의 closed_loop_gate_passed와 recommended_mode에 결과를 기록한다.

상한 3 실차 기록 drive_model8_response_active_limit3_20261203_165314에서는
사용자가 충돌 없이 반복 주행 후 정지했다고 보고했다. 약167초의 유효 주행에서
보정 후보와 /drive 및 mux 출력이 일치했고, 기록된 VESC 오류는 없었다.
이는 이 트랙의 상한3 조건에서 얻은 실험 결과이며 고속 검증을 뜻하지 않는다.

사용자가 요청한 상한6 직접 시험은 다음 두 인자를 **함께** 지정한다.

~~~bash
speed_limit:=6.0 \
response_compensation_experimental_max_speed:=6.0
~~~

프로필 파일과 active 인자는 위와 동일하다. 실험 인자의 기본값은0(범위 확대 없음)이며,
현재 지원하는 실험 상한은6이다. 프로필의 원래 데이터 범위3과 계수를 변경하지 않고
기존 계수를 고속으로 외삽한다. 시작 로그에 데이터 범위와 요청 상한을 따로 출력한다.
가감속 제한2/3, 조향 보정 폭·출력 한계, 키보드 정지·heartbeat·scan watchdog는 유지된다.
현재 속도 보정식은 입력6을 약5.66m/s의 최종 명령으로 바꾸며, 지면 속도6을 보장하지 않는다.
단계별 시험을 거치지 않은 고속 실험으로, 주행 안정성이 검증된 설정은 아니다.
설정 변경은 정지 후 런치를 재시작해야 적용된다.

상세 근거: [응답 비교/보정 보고서](../../reports/model8_response_compensation_20261203.json),
[궤적·명령·응답 그림](../../reports/model8_response_compensation_20261203_artifacts/comparison.png),
[폐루프 검증](../../reports/model8_response_closed_loop_20261203.json).

## 모델 9: 응답 보정을 학습한 최종 명령 정책

모델 8 원본과 응답 보정 프로필은 보존한다. 모델 9는 같은 예선 맵과 속도 명령 상한
6m/s에서, 라이다 CNN에 GRU 기억을 추가해 **차량에 보낼 최종 조향·속도 명령**을 학습한다.
4프레임 × 1080개 거리값을 받고 각 프레임에서 4개씩 평균하는 방식은 유지한다.
모델은 이전 명령과 GRU 기억을 사용하며 지도·위치·전문가는 입력받지 않는다.
40Hz를 기준으로 학습하며, 시간 간격이 크게 벌어지면 기억을 초기화한다.
정지, heartbeat 상실 또는 오래된 센서 입력으로 정지할 때 관측 이력과 GRU 상태를 지운다.

학습 환경에는 성공한 상한3 실차 기록에서 추정한 조향 지연·크기·편향, 속도 응답과
지역 이동 방향을 반영한다. 속도는 ERPM/3350 환산이고 회전은 라이다 정합 추정이므로
독립적인 지면 속도/바퀴 조향각 측정이나 검증된 실차 복제 모델은 아니다.
별도 상한6 기록의 명령은 학습 정답이나 체크포인트 선택에 사용하지 않는다.
전문가는 지도와 차량 상태로 짧은 미래의 차체 여유를 검사하며, 완주한 주행의 최종 명령만
정답으로 수집한다. 실패한 주행은 버리지 않고 진단 기록으로 보존한다.
성공한 실차 상한3 기록은 보조 자료로 10% 확률로 섞되 속도 손실 가중치는0.2로 낮춘다.
이는 보정된 실차의 느린 속도와 조향 진동을 그대로 주된 정답으로 삼는 것을 줄이려는 설정이다.

초기 전문가 수집32개 중 완주30개를 학습에 사용하고 충돌2개는 제외했다.
이 결과는 전문가가 모든 응답 조건에서 성공했다는 뜻이 아니다. 조향 이득의 임의 ±12%
변화 가정에서는 급한 코너에서 실패가 있었으며, 후속 학습·선택에서는 ±4%, 최종 시험에서는
±5%를 명시적인 가정으로 사용한다. 이 범위는 실차 불확실성의 측정된 신뢰구간이 아니다.
코너 계획 횡가속도는 기존 모델8 전문가의6 대신4m/s²를 사용했고, 명령 상한6은 유지한다.
따라서 이 실험은 신경망 구조만 바꾼 비교가 아니다.

학습 및 검증 프로그램:

~~~bash
# 프로젝트 루트, 시뮬레이션용 가상환경에서 실행. 출력 폴더가 있으면 덮어쓰지 않는다.
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/train_response_policy.py \
  --lookahead .8 --lateral-acceleration 4 --horizon-scale 1 \
  --steering-slew 3.5 --mpc-teacher --workers 4 \
  --initial-updates 1600 --round-updates 800 --rounds 2 --collect-episodes 32
~~~

이 명령은 이미 추출한 로스백 분석 캐시를 사용한다. `--real-train`, `--real-heldout`,
`--plant`, `--output`으로 위치를 바꿀 수 있다. 새 전문가 수집에서 하나라도 충돌하면
자동으로 학습을 중단한다. 감사한 기존 수집 중 완주 주행만 재사용할 때는
`--reuse-complete-base /path/to/previous_run/data/base`를 명시한다. 원래 수집의 실패 비율과
제외한 seed도 protocol.json에 함께 기록한다. 원시 로스백과 학습 데이터는 Git에 넣지 않는다.

모델 파일은 다음 경로를 사용한다.

~~~text
results/imitation/9_bc_gru_qualifying_realresponse_6mps_avgpool4_270pts_4frames/sim2real/driving_policy.ts
~~~

배포 파일의 입력 계약은 f1tenth-recurrent-lidar-v2다. 기존 모델의 v1 계약도 계속 지원한다.
Jetson에서 새 실행 코드를 받아 f1tenth_stack을 다시 빌드해야 한다. 모델 파일만 복사하면
이전 실행 코드는 v2를 읽지 못한다. 기존 모델8 보정을 중복 적용하면 실행을 거부한다.

Jetson에서 **구동하지 않고 출력부터 확인하는 명령**은 다음과 같다.

~~~bash
cd ~/Autonomous-Driving-2026-team2
source install/setup.bash
source ~/venv/torch210/bin/activate
colcon build --symlink-install --packages-select f1tenth_stack
source install/setup.bash

ros2 launch f1tenth_stack bringup_launch.py \
  project_root:=/home/team2/Autonomous-Driving-2026-team2 \
  agent_python:=/home/team2/venv/torch210/bin/python \
  policy_file:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth/results/imitation/9_bc_gru_qualifying_realresponse_6mps_avgpool4_270pts_4frames/sim2real/driving_policy.ts \
  agent_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/agent_model9.yaml \
  vesc_config:=/home/team2/Autonomous-Driving-2026-team2/src/f1tenth_ros/f1tenth_stack/config/vesc.yaml \
  speed_limit:=3.0 enable_speed_limiter:=false \
  left_turn_assist:=false keyboard_control:=true dry_run:=true
~~~

모델9 비교에서는 외부 응답 보정 파일을 지정하지 않고 일반 가감속 제한을 끈다.
이는 가감속 동작을 최종 명령 정답으로 학습하기 때문이며, 학습된 모델이 모든 상황에서
2/3m/s²를 반드시 만족한다는 수학적 보장은 아니다. 절대 속도 상한, 키보드 s 정지,
heartbeat/센서 watchdog는 유지된다. 별도 터미널에서
`ros2 run f1tenth_stack agent_keyboard`를 실행하고 l을 눌러야 예측을 시작한다.
dry_run=true에서는 예측만 하고 차량에 주행 명령을 보내지 않는다.
실차 주행은 출력·정지 동작과 검증 보고서를 확인한 후 dry_run=false로 별도 실행한다.
이 모델은 새 실차 검증 전의 실험 후보이며, 8m/s 모델이나 임의 트랙 완주 모델이 아니다.

### 2026-12-04 학습 결과

학습에 사용하지 않은12개 출발 조건에서 네 후보를 비교하여, 기본 BC 후보를 선택했다.
추가 수집 학습2회와 코너 비중을 높인6000회 추가 학습 후보는 완주 성능이 더 낮아 채택하지 않았다.
따라서 선택된 모델9 가중치에는 DAgger 추가 학습이 들어 있지 않다.
초기 개발 seed 일부가 추가 수집과 겹친 것을 감사에서 발견하여 원래 개발 점수를 폐기했고,
실제 수집 seed와 겹치지 않는12000번대 seed로 모든 후보를 다시 선택했다.
최종13000번대24개 시험은 선택 이후에 실행했으며 가중치 선택에 사용하지 않았다.

다음은 **실차가 아닌 추정 차량 응답 시뮬레이션**의 결과다. 모든 시험의 요구 완주는5바퀴다.

| 설정 | 평균 추정 응답: 12개 시험 | 같은 조건의 평균 랩타임 | 응답 변화: 별도24개 시험 |
|---|---:|---:|---:|
| 모델8 + 기존 응답 보정 | 12/12 완주 | 18.94초 | 16/24 완주 |
| 모델9, 외부 응답 보정·일반 가감속 제한 없음 | 12/12 완주 | 22.01초 | 21/24 완주 |

모델9의 실패3개 seed는13003·13007·13023이다. 동일 조건을 전문가로 다시 운전해도
3개 모두 충돌했다. 이는 전문가/응답 가정의 개선 필요성을 보여 주며, 해당 조건이 실제
차량에서 물리적으로 불가능하다는 뜻은 아니다. 외부 보정 흡수의 실험 결과는 얻었지만,
더 빠른 모델 또는 충돌 없는 실차 교체 모델로 승인한 것은 아니다. 현재 권고는 dry-run 비교다.

별도로 보관한 실차 상한6 기록7360개 상태에서, 실제 전송했던 보정 명령에 대한 조향 오차는
모델8 원출력0.0536rad, 모델9 출력0.0302rad였고 속도 오차는 각각0.571·0.491m/s였다(RMSE).
이 비교는 기록된 관측과 이전 명령을 공급한 재생 시험이므로 새 모델의 실제 폐루프 주행 결과가 아니다.
CPU 중앙 추론 시간은 노트북에서 약0.45ms였고 CPU/CUDA 출력 차이를 확인했다.
관련 소프트웨어 테스트63개가 통과했으며, 실제 ROS/Jetson 실행과 실차 주행은 아직 하지 않았다.

추가 학습과 독립 검증·그림 생성을 실행하는 도구는 다음과 같다.

~~~bash
RUN=src/f1tenth/results/imitation/9_bc_gru_qualifying_realresponse_6mps_avgpool4_270pts_4frames
python src/f1tenth/finetune_response_policy.py "$RUN" --updates 6000
python src/f1tenth/finalize_response_policy.py "$RUN" --workers 4
python src/f1tenth/evaluate_response_central.py "$RUN" --workers 4
python src/f1tenth/diagnose_response_policy_failures.py "$RUN" --workers 3
python src/f1tenth/report_response_policy.py "$RUN"
~~~

각 도구는 기존 stage3 또는 이미 동결한 최종 검증을 덮어쓰지 않는다. 완료된 실험을 재사용해
그림만 다시 만들려면 마지막 report_response_policy.py만 실행한다. 학습/최종 검증을 다시
시작하려면 별도 출력 폴더를 사용한다. 수집기·실행기 소스를 학습 프로세스 실행 중 수정하지 않는다.

자료: [학습·검증 보고서](../../reports/model9_response_training_20261204.json),
[응답 추정](../../reports/model9_response_identification_20261204.json),
[비교 그림](../../reports/figures/model9_response_training_20261204.png).
추가 수집 방식 참고: [DAgger 원 논문](https://proceedings.mlr.press/v15/ross11a.html).

### 보정 전 모델8 실차 기록으로 만든 별도 평가 환경 (2026-12-04)

모델9 학습에 쓴 성공 주행 기록과 구분하기 위해, **응답 보정과 좌회전 보조를 적용하지 않은
모델8**의 두 실패 주행을 별도 차량 응답 추정/검증 자료로 사용했다. 이때도 실차에는
속도 상한3m/s와 일반 명령 가속2m/s²·감속3m/s² 제한이 있었다. 따라서 여기서
‘보정 없음’은 응답 보정·좌회전 보조가 없다는 뜻이며 모든 제한을 해제했다는 뜻이 아니다.

- 응답 추정: `drive_model8_limit3_20261203_154245`의 충돌 전 구간.
- 별도 검증: `drive_model8_limit3_retry_20261203_154744`의 충돌 전 구간.
- 새 추정의 속도 기준: 실차 캘리브레이션을 적용한 ERPM/3350. 회전 응답은 라이다 점군 정합으로 추정.
- 두 번째 기록, 모델9의 가중치·출력·완주 성적은 응답 추정 목적함수에 사용하지 않음.
- 모델8·9 가중치와 실차 설정을 변경하지 않음. 새로운 학습/체크포인트 선택 없음.

먼저 12월3일의 라이다 이동속도 기반 기존 추정값도 그대로 검사했다. 그 환경에서는 상한3·6에서
모델8 원본과 모델9가 각각12개 시험 모두 충돌했다. 이 결과도 폐기하지 않고
`reports/model9_independent_raw8_response_20261204.json`에 남겼다. 측정 기준의 영향을 구분하기 위해,
모델9 학습 때와 동일한 ERPM 속도 기준·파라미터 범위를 사용한 별도 추정을 첫 번째 원본 기록에만
적용했다. 두 결과는 서로 다른 출력 폴더에 저장하며 성적을 보고 계수를 선택하지 않는다.

평가기는 이 응답값을 고정한 뒤 모델이 새로 생성되는 라이다 입력을 보면서 직접 주행하도록 한다.
기록된 라이다를 모델9에 단순 재생한 결과가 아니다. 동일한12개 출발 조건(seed21000–21011)에
각각5바퀴를 요구하며, 실차에서 성공했던 ‘모델8 + 기존 응답 보정’도 대조군으로 포함한다.
모델9에는 외부 응답 보정·일반 가감속 제한을 추가하지 않고, 설정한 속도 상한만 적용한다.

~~~bash
# 프로젝트 최상위 폴더. 원본 추출자료 reports/data/model8_response_20261203/{train,validation}.npz 필요.
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/evaluate_independent_real_response.py \
  --output reports/data/model9_independent_raw8_erpm_response_20261204 \
  --speed-source erpm3350 --positive-control --workers 4 --starts 12 --laps 5
~~~

기존 출력 폴더는 기본적으로 덮어쓰지 않는다. 재실행은 새 출력 폴더를 사용하거나 `--resume`을
명시한다. resume은 응답값·모델 해시·프로토콜 일치를 확인하고 같은 조건의 평가를 다시 실행하며,
응답 추정을 다시 최적화하지 않는다. 모델9 성적에 맞춘 계수 조정에 사용하지 않는다.

**해석 범위:** 별도 검증 기록에서 응답 오차가 줄어도 실제 충돌 구간의 위치와 출발 자세를
지도에 등록한 것은 아니다. 따라서 동일 코너·동일 시점 충돌을 재현했다는 주장은 하지 않는다.
시뮬레이터 방정식의 종류 자체는 모델9 학습 환경과 같고, 데이터와 추정 계수가 별도라는 의미다.
상한6m/s 시험은 응답 추정에 사용한 상한3m/s 기록 밖의 예측이다. 전류 보호·배터리·타이어
한계까지 식별한 실차 복제본이 아니므로, 모델9의 실차 완주나 고속 안전성을 입증하지 않는다.

두 번째 원본 주행은 계수 추정에 쓰지 않고 검사했다. ERPM 기준 새 응답을 적용했을 때,
기존 시뮬레이터 대비 속도 RMSE는0.227→0.101m/s, 회전속도 RMSE는0.333→0.208rad/s로 감소했다.
같은 명령을 넣어 라이다 추정 궤적과 비교한 누적 위치 RMSE는10.79→3.03m였다.
응답은 가까워졌지만 약22초 구간에서 위치 오차3m가 남아 정확한 실차 궤적 재현으로 볼 수 없다.

ERPM 기준 별도 응답 환경에서의 결과는 다음과 같다. 모든 완주는 **5바퀴를 끝낸 시험 수/12개 출발 조건**이다.

| 실행 설정 | 명령 상한3m/s | 평균 랩타임 | 명령 상한6m/s: 기록 범위 밖 예측 | 평균 랩타임 |
|---|---:|---:|---:|---:|
| 모델8, 응답 보정 없음·일반 가감속 제한 유지 | 0/12 | 완주 없음 | 12/12 | 20.07초 |
| 모델8 + 기존 응답 보정·일반 가감속 제한 유지 | 12/12 | 23.11초 | 12/12 | 19.58초 |
| 모델9, 외부 응답 보정·일반 가감속 제한 없음 | 12/12 | 25.51초 | 12/12 | 22.74초 |

상한3에서 원본 모델8이 실패하고 보정 모델8이 성공한 방향은 과거 실차 관찰과 일치한다.
다만 실제 출발 자세를 맞춘 동일 코너 재현은 아니다. 상한6에서 원본 모델8이 성공한 것을
‘더 빠르면 실차에서도 안전하다’로 해석하면 안 된다. 속도 상한 변경은 코너 진입 위치와 이후
라이다 입력·출력도 바꾸므로 폐루프의 성공 여부가 상한에 단조롭게 비례하지 않는다.
이 환경의 상한6 결과 자체도 낮은 속도 자료에서 범위를 벗어나 예측한 값이다.

모델9는 모델8+보정보다 상한3에서 약10.4%, 상한6에서 약16.2% 느리다.
라이다 이동속도 기반 과거 추정 환경에서는 두 모델 모두 실패했다는 결과도 여전히 유효하다.
따라서 새 환경에서의 완주를 근거로 기존 응답 변화 시험의 모델9 충돌3건을 취소하거나,
실차 주행에 대한 통과 판정을 내리지 않는다. 응답 추정 방식에 대한 민감도가 남아 있다.

자료: [독립 환경 평가 보고서](../../reports/model9_independent_raw8_erpm_response_20261204.json),
[실측 응답·같은 명령 비교 그림](../../reports/figures/model9_independent_raw8_erpm_response_20261204_same_commands.png),
[지도 위 시뮬레이션 궤적](../../reports/figures/model9_independent_raw8_erpm_response_20261204_trajectories.png),
[완주 비교](../../reports/figures/model9_independent_raw8_erpm_response_20261204.png).

이미 계산한 결과를 감사하고 그림만 다시 생성하려면 다음 명령을 사용한다.

~~~bash
python src/f1tenth/evaluate_independent_real_response.py \
  --output reports/data/model9_independent_raw8_erpm_response_20261204 --render-only
~~~

### 모델10: 모델9 방식에서 속도 상한만8m/s로 확장한 실험

모델9의 기존6m/s 파일은 보존하고, 새 데이터와 학습 결과는
`results/imitation/10_bc_gru_qualifying_realresponse_8mps_avgpool4_270pts_4frames`에 별도로 저장한다.
실행 상한만 바꾼 모델이 아니라, 전문가의 속도 상한·모델의 물리 출력 범위를 모두0–8m/s로
확장해 다시 학습하는 실험이다. 학습 정답과 내부 이전 명령도0–8 범위에 맞춰 변환한다.
모델8 초기 가중치를 불러올 때는 기존1–6m/s 출력의 물리 단위를 유지하며8m/s로 비례 확대하지 않는다.

횡가속도4m/s², lookahead0.8m, 전문가 명령 가속2·감속3m/s², 조향 변화율3.5rad/s,
저장된 차량 응답 조건, 라이다4프레임·4개 평균·CNN+GRU96 구조는 모델9와 같다.
모델9와 같은 초기 모델8 가중치, 기본1600회·추가 수집 학습2회 각800회, 실제 상한3 기록의
보조 표본10%·속도 손실 가중치0.2를 사용한다. 이는 선택된 모델9 가중치를 직접 이어 학습하는
방식이 아니라 같은 초기 조건과 학습 절차를8m/s 범위로 반복하는 비교다.

모델9의 기본 데이터는 초기 전문가 구현으로 수집된 것을 재사용한 자료였다. 이후 개선된 현재
전문가/난수 생성 코드를 그대로 쓰면 속도 외의 조건까지 바뀐다. 이를 검사하기 위해 당시
기본 전문가 구현(0.8초 예측·0.05초 간격)을 별도 보존하고, 저장된 차량 응답값과 함께 사용한다.
먼저 상한6의 한 에피소드에서 라이다·정답·이전 명령·실행 명령 배열이 기존 저장본과 정확히
일치하는지 검사한다. 이 검사를 통과한 뒤8m/s 데이터를 수집한다. 추가 수집 단계는 모델9 당시의
개선된 전문가 구현과 각 단계에 저장된 차량 응답값을 사용한다.

기본 데이터는2바퀴를 완주한30개 에피소드로 맞춘다. 먼저 기존과 같은 seed9400–9431과 실제
저장된32개 차량 응답값을 검사한다. 30개가 안 되면 같은 응답값을 seed9432–9463의 새 출발
흔들림 조건에 배정하여 검사한다. 성공한 에피소드 중 seed 순서로 처음30개만 사용한다.
충돌한 데이터는 학습 정답으로 사용하지 않으며 실패율도 기록한다. 속도 변경에 따라 성공하는
seed가 달라질 수 있으므로 두 모델의 학습 데이터가 동일한 관측·행동인 것은 아니다.
추가 수집도 기존 기록의 seed9600–9631·9700–9731을 사용한다.
선택용22000–22011, 최종 응답 변화23000–23023과는 분리한다.

초기에 현재 난수 설정/전문가로 수집한 진단 자료는 조건 차이를 발견한 즉시 학습 전에 중단했다.
`results/response_speed_attempts/20261204_current_randomization_diagnostic`에 보관하며 모델10 학습에는
사용하지 않는다. 이 진단 자료의 실패율을 속도 상한만 바꾼 실험 결과로 해석하지 않는다.

선택된 가중치를 고정한 뒤 다음을 비교한다.

- 기존 독립 ERPM 응답 환경: 모델9 상한6 / 모델10 상한6 / 모델10 상한8.
- 기존 라이다 이동속도 기반 대체 응답 환경: 위와 같은 세 설정. 불리한 환경도 숨기지 않는다.
- 학습 차량 응답을 변화시킨 별도24개 조건: 모델9 상한6 / 모델10 상한8.

독립 환경의 지도·응답 계수·출발 조건은 직전 비교와 같다. 각 출발 조건에서5바퀴를 요구하고,
기존 모델9 상한6의 전체 궤적이 직전 평가와 재현되는지 확인한다. 독립 환경 데이터는 모델10의
전문가 정답·학습·가중치 선택에 사용하지 않는다. 모든 실행에 외부 응답 보정과 일반 가감속
제한을 추가하지 않는다. 전문가 정답에 포함된 가감속 계획은 유지한다.

~~~bash
# 프로젝트 최상위. 완료된 결과가 있으면 덮어쓰지 않는다.
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/train_response_speed_variant.py --workers 4
~~~

8m/s는 명령 상한이다. 짧은 직선과 횡가속도·제동 조건 때문에 실제 전문가/학습 모델이8m/s를
선택하지 않을 수 있다. 특히 실차 응답 자료는 상한3m/s 주행에서 얻었으므로6·8m/s 평가는
범위를 벗어난 시뮬레이션 예측이다. 실제 차량 최고속도·타이어·배터리·전류 보호 한계를
측정하거나 보장하는 실험이 아니다. 기존 모델·차량 보정 설정·실차 기본 실행값은 바꾸지 않는다.

실제 조건을 맞춘 기본 전문가 수집은 모델9와 동일한32개 조건에서30개가 완주했고,
실패 seed도9402·9415로 같았다. 이30개를 그대로 비교하면 다음과 같다.

| 전문가 기본 데이터 | 모델9 상한6 | 모델10 상한8 |
|---|---:|---:|
| 완주 에피소드 수 | 30 | 30 |
| 평균 랩타임 | 22.4629초 | 22.4596초 |
| 평균 속도 명령 | 2.74622m/s | 2.74671m/s |
| 최고 속도 명령 | 6.000m/s | 6.738m/s |
| 속도 명령이6m/s를 넘는 표본 비율 | 0% | 약0.647% |

상한8 전문가의 시뮬레이션 최고속도는 약5.70m/s였다. 이 트랙·횡가속도·가감속 조건에서는
속도 상한6이 전문가 랩타임의 주요 제한이 아니었다는 근거다. 학습 모델이8m/s 범위로 출력할 수
있게 되더라도, 전문가가 거의 사용하지 않은 고속 주행을 충분히 배웠다고 주장할 수 없다.

#### 모델10 학습·독립 평가 결과

기본1600회 후보의 개발 검증은10/12 완주, 추가 수집 학습 후보들은7/12·6/12였다.
완주 수 우선 규칙으로 **기본 BC 후보(stage0)**를 선택했다. 추가 수집 학습은 실제로 실행했지만,
선택된 가중치에는 포함되지 않았다. 기본·추가 수집 각각32회 중30개의 완주 자료만 학습에 사용했다.
최종 파일은 `sim2real/driving_policy.ts`이며 SHA256은
`50716c526a22a229ae1a4f09f9287b15e9cad13f0764ca35dc6d7a47cf3ffccf`다.

동일한 독립 ERPM 응답 환경, 동일12개 출발 조건, 시험당5바퀴 결과:

| 모델 / 실행 명령 상한 | 완주 | 평균 랩타임 | 평균 시뮬레이션 속도 | 최고 시뮬레이션 속도 |
|---|---:|---:|---:|---:|
| 모델9 / 6m/s | 12/12 | 22.7442초 | 2.5703m/s | 5.1788m/s |
| 모델10 / 6m/s | 12/12 | 23.1713초 | 2.5253m/s | 5.0789m/s |
| 모델10 / 8m/s | 12/12 | 23.1713초 | 2.5253m/s | 5.0789m/s |

기존 모델9의 이 시험은 직전 평가의 전체 궤적까지 그대로 재현했다. 모델10은 모델9보다
평균0.4271초, 약1.88% 느렸다. 모델10의 상한6과8은12개 시험의 궤적이 정확히 같았다.
이를 확인하기 위해 매 제어 시점의 원출력을 관찰하는 별도 재실행을 했으며, 원래 궤적도
정확히 재현되었다.55,611개 출력 중 최고 속도 명령은5.7966m/s,6m/s 초과 비율은0%였다.
따라서 이 시험에서 실행 상한8은 활성화되지 않았다.0.1초 간격 그래프 표본만으로 추측한 결과가 아니다.

더 넓은 검증에서는 다음과 같았다. 모든 시험의 요구 완주는5바퀴다.

| 환경 | 모델9 상한6 | 모델10 상한8 |
|---|---:|---:|
| 저장된 라이다 이동속도 기반 대체 응답,12개 조건 | 0/12 | 0/12 |
| 학습 응답을 변화시킨 새24개 조건 | 21/24 | 19/24 |

이 학습 시도에서 모델10은 더 빠르거나 더 높은 완주율을 보이지 않았다. 전문가 자체의 랩타임이
거의 같고 고속 정답이 드물다는 사실은 상한 상향만으로 개선되지 않은 이유를 뒷받침한다.
모델9보다 약1.9% 느려진 차이의 원인을 상한 하나로 단정하지는 않는다. 출력 정규화 범위도
달라졌고 학습은 각 설정에서 난수 시드 하나로 실행했으므로, 그 영향의 분리는 별도 실험이 필요하다.
실차 교체 후보로 통과시킨 결과가 아니다.

관련 소프트웨어 테스트74개가 통과했다. 선택된 내보내기 파일의 상한8·상태 초기화·비활성 시간
특징을 확인했고 CPU/CUDA 출력 차이는 최대 조향 약0.000061rad, 속도0.000133m/s였다.
노트북 CPU 중앙 추론 시간은 약0.53ms였으며 병렬 시뮬레이션 실행 중 측정한 값이다.
Jetson/ROS 실차 실행은 이번 작업에서 하지 않았다.

자료: [학습·전체 평가 보고서](../../reports/model10_response_8mps_training_20261204.json),
[완주·랩타임 그림](../../reports/figures/model10_response_8mps_training_20261204.png),
[전문가 정답·모델 속도 선택 그림](../../reports/figures/model10_response_8mps_speed_choice_20261204.png),
[전체 제어 시점 속도 감사](../../reports/model10_response_8mps_command_audit_20261204.json).

학습이 완료된 결과에 대해 속도 명령을 다시 관찰하고 보고서를 재생성하려면 다음을 사용한다.
모델 가중치나 응답 계수를 다시 학습하지 않는다.

~~~bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/audit_response_speed_commands.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/report_response_speed_variant.py
~~~

## 2026-12-04 더 빠른 전문가를 찾는 속도 계획 실험

모델10에서 상한만8m/s로 바꿔도 빨라지지 않아, 학습을 추가하기 전에 **전문가가 실제로 더 빠르게 반복 완주할 수 있는지** 비교했다.
이 실험의 결과는 지도를 아는 전문가의 결과이며, LiDAR만 입력받는 새 신경망의 성능이 아니다.
기존 모델8·9·10의 가중치, Jetson의 VESC 설정, 시뮬레이션의 차량 응답 계수는 변경하지 않았다.

`search_response_speed.py`는 같은6개 출발/차량 조건에서 중심선, 기존 레이스라인,
횡가속도 계획4/5/6m/s², 계획 가감속, 명령 가감속을 비교한다.
중심선을 유지하고 횡가속도만6으로 올린 경우, 완주한 시험의 랩타임은 줄었지만6회 중1회 충돌했다.
기존 레이스라인 파일에는 lat4/계획 가감속2의 속도 상한이 이미 저장돼 있었다.
따라서 레이스라인 파일을 그대로 쓰고 바깥 설정만 올리는 시험은 이 제한의 영향도 받는다.

`search_response_speed_routes.py`는 **기존에 최적화한 레이스라인의 좌표를 유지**하고,
곡률·횡가속도·가감속 조건에 맞게 저장된 속도 계획까지 다시 계산한다.
이후 Pure Pursuit와 예측 제어가 모두 같은 레이스라인을 사용한다.
`ResponseTeacher`의 명령 가감속 옵션은 학습 정답과 예측 제어 내부에 함께 반영된다.
이는 차량의 실제 가속 능력이나 모터 전류 제한을 높이는 변경이 아니다.

선별 시험에서는 다음 결과를 얻었다. 각각 같은6개 조건에서2바퀴 완주를 요구하며,
평균 랩타임은 정지 상태에서 출발하는 시간까지 포함한다.

| 전문가 설정 | 2바퀴 완주 시험 | 평균 랩타임 |
|---|---:|---:|
| 중심선, 횡가속도4, 계획2, 명령 가속2/감속3 | 6/6 |21.62초|
| 중심선, 횡가속도6 | 5/6 |18.67초 — 완주 시험만|
| 레이스라인, 속도 계획 재계산, 횡가속도6, 계획2 |6/6|17.48초|
| 위 조건에서 계획 가감속3 |6/6|16.72초|
| 위 조건에서 명령 가속3/감속4 |6/6|16.33초|

가장 빠른 완주 후보를 고정한 뒤, 선별에 쓰지 않은 출발 조건12개에서5바퀴씩 추가 평가한다.
학습에 사용했던 응답 계수 계열과, 별도 원본 모델8 주행으로 추정했던 ERPM속도/라이다속도 응답을 각각 평가한다.
최종 시험 결과를 보고 선별 설정을 다시 바꾸지 않는다.
신경망을 새로 학습하려면 이 전문가의 완주 데이터부터 수집하고,
모델 선택용 시험과 최종 평가용 시험을 다시 분리해야 한다.

추가 평가 결과는 다음과 같다. 평균은 완주한 시험만 포함하며,
학습 응답 계열에서는 두 설정이 모두 완주한11개 시험의 짝지은 비교도 보고서에 별도로 기록했다.

| 차량 응답 조건 | 보수적 중심선 전문가 완주 | 빠른 레이스라인 전문가 완주 | 평균 랩타임: 중심선 → 레이스라인 |
|---|---:|---:|---:|
| 학습 응답 계열, 계수 변동 포함 |11/12|12/12|21.31 →16.21초|
| 별도 원본 모델8의 ERPM속도 기반 추정 |12/12|12/12|21.17 →15.94초|
| 별도 원본 모델8의 라이다속도 기반 추정 |0/12|12/12|완주 없음 →16.33초|

빠른 전문가는 추가 시험36회에서 각각5바퀴, 총180바퀴를 충돌 없이 완료했다.
이는 시뮬레이터의 충돌 플래그 기준이다. 이후 차체 전체와 벽의 간격을 별도로 검사하니,
영상의5바퀴 기록에서는 최소4.4cm, 추가 시험36회의10Hz 궤적에서는 최소2.0cm까지 좁아졌다.
36회 모두10cm 이내로 벽에 접근했다. 기존 후보 선별에는 최소 여유 거리 기준이 없었다.
실차 적용을 위한 학습 전문가 확정에는 경로·예측 제어·최종 평가에 여유 거리 조건을 추가해야 한다.
15cm는 다음 실험의 목표 후보이며, 아직 달성하거나 실차 검증한 값이 아니다.
[차체 여유 거리 보고서](../../reports/fast_expert_clearance_audit_20261204.json)와
[위험 구간 확대 그림](../../reports/figures/fast_expert_clearance_audit_20261204.png)을 참고한다.
이 전문가는 각 시험의 지도·위치·응답 계수를 알고 제어한다.
같은 성능이 LiDAR 전용 신경망에 자동으로 옮겨지는 것은 아니므로, 새로운 학습 모델의 성능으로 인용하면 안 된다.
이번 작업에서는 모델11 학습이나 실차 배포를 진행하지 않았다.
관련 자동 테스트38개를 통과했다.
검증 계산을 빠르게 하는 경로 검색도 추가했으며, 저장된 예전 제어기와16개 상태의 명령 및 전체2바퀴 궤적이 정확히 일치함을 확인했다.

~~~bash
# 저장된 실험 결과를 덮어쓰지 않으며, 이미 폴더가 있으면 실행을 중단한다.
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/search_response_speed.py --workers 6
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/search_response_speed_routes.py --workers 4
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python src/f1tenth/report_response_speed_search.py
~~~

중단된 최종 시험은 `audit_response_projection.py`로 계산 변경의 동일성을 확인한 뒤
`resume_response_speed_finals.py --workers 12`로 이어서 실행할 수 있다.
완료된 시험은 재사용하고, 새로 완료되는 각 시험도 즉시 저장한다.

전체 결과는 [속도 개선 실험 보고서](../../reports/response_speed_improvement_20261204.json),
[비교 그림](../../reports/figures/response_speed_improvement_20261204.png)에 저장한다.
현 시뮬레이션은 고속 타이어 접지 한계, 과전류 정지, 배터리·온도 한계를 재현하지 않는다.
따라서 이 결과만으로 실차 최고속도가8m/s라고 결론낼 수 없다.

### 실차 유사 응답에서 빠른 전문가 주행 영상 보기

[5바퀴 전체 MP4](video/real_like_fast_expert_20261204/fast_expert_real_like_5laps.mp4),
[한 바퀴 GIF](video/real_like_fast_expert_20261204/one_lap_preview.gif),
[정지 화면](video/real_like_fast_expert_20261204/preview.png)을 생성했다.
별도 원본 모델8 주행의 ERPM속도 기반 응답을 그대로 적용하고 seed26000을 재실행했다.
5바퀴79.5초, 평균 랩15.90초, 최고속도6.85m/s이며 충돌 없이 완료했다.
기존에 평가한 같은 시험의 전체 궤적이 정확히 재현됐음을 확인했다.

영상은1배속,20fps이고 물리 계산은40Hz다.
왼쪽에는 전체 지도와 주행 궤적, 오른쪽에는 차량 주변 라이다와 지도,
아래에는 목표 속도/시뮬레이션 속도와 조향 명령/유효 조향 응답을 표시한다.
이 영상은 지도를 사용하는 전문가의 시뮬레이션이며, 새로 학습한 신경망이나 실차 녹화가 아니다.
계수·설정·파일 해시·동일성 검증은 같은 폴더의 `manifest.json`에 기록했다.

~~~bash
# 프로젝트 최상위 폴더에서: 새 출력 폴더에 재실행 및 영상 생성
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/jiwon/venv/torch210/bin/python \
  src/f1tenth/render_real_like_expert.py \
  --output src/f1tenth/video/real_like_fast_expert_replay

# 이미 만들어진5바퀴 영상 열기
xdg-open src/f1tenth/video/real_like_fast_expert_20261204/fast_expert_real_like_5laps.mp4
~~~

## 2026-12-04 모델 11: 빠른 전문가 신경망 학습 — 단독 주행 검증 실패

**학습 파일은 생성했지만 실차에 배포할 성능을 확보하지 못했다.**
앞 절의 빠른 전문가는 지도·차량 상태·차량 응답 계수를 알고 경로를 계획하는 제어기다.
그 전문가의 완주 성적을 아래 LiDAR 신경망의 성적으로 해석하면 안 된다.

- 모델 폴더: `results/imitation/11_bc_gru_qualifying_fast_raceline_8mps_dagger_avgpool4_270pts_4frames/`
- 내보낸 파일: 위 폴더의 `sim2real/driving_policy.ts` (약 2.7 MiB).
- 최종 성적·학습 조건·파일 해시: 프로젝트 최상위의
  `reports/model11_fast_response_training_20261204.json`.
- 비교 그림: `reports/figures/model11_fast_response_training_20261204.png`.
- 첫 실패 시도: `reports/model11_initial_training_attempt_20261204.json`.
- 재현 코드: `train_fast_response_policy.py`, `report_fast_response_policy.py`.

### 무엇을 학습했는가

전문가의 레이스라인, 횡가속도 6 m/s², 속도 명령 상한 8 m/s,
계획 가속·감속 3/3 m/s², 명령 가속·감속 3/4 m/s²를 고정했다.
전문가의 작은 벽 간격을 넓히거나 속도 계획을 낮추지 않았다.
학습 대상은 이 전문가가 실차 유사 응답 시뮬레이터에서 내보낸 최종 조향·속도 명령이다.

신경망의 외부 입력은 시간순 LiDAR 4프레임이다. 프레임마다 1080개 거리값을
공간적으로 4개씩 평균해 270개로 만든다. 시간에 걸쳐 네 프레임을 평균하는 방식이 아니다.
CNN과 GRU(상태 크기 96)가 이를 처리하며, 이전에 실행한 명령과 GRU 상태는 내부 기억으로 유지한다.
실행할 때 지도, 차량 위치, 전문가 또는 차량 응답 계수를 입력하지 않는다.

학습 중 초기 명령 급변과 조향 포화 표현 문제를 확인해 구조를 수정했다.
최종 파일에는 전문가와 같은 명령 변화율 상한(조향 3.5 rad/s, 가속 3 m/s²,
감속 4 m/s², 기준 40 Hz)이 **명시적인 구조 제약**으로 들어 있다.
이 수치는 신경망이 학습한 값이 아니다. 별도의 벽 간격 보정이나 기존 외부 응답 보정은 적용하지 않았다.

### 데이터와 학습 단계

충돌한 에피소드는 학습 데이터에서 제외하고, 2바퀴 완주한 데이터만 사용했다.
실패한 수집 시도도 결과 JSON으로 보존했다.

| 데이터 | 채택 에피소드 | LiDAR·행동 쌍 | 비고 |
|---|---:|---:|---|
| 전문가 단독 | 48 | 63,096 | 원본 빠른 전문가 |
| 첫 시도의 교정 데이터 | 9 | 12,607 | 첫 시도 수집 32회 중 완주한 9회 |
| 교정 수집 1 | 32 | 41,831 | 전문가 개입 확률 85%, 경로 이탈 시 추가 개입 |
| 교정 수집 2 | 31 | 40,594 | 전문가 개입 확률 60%, 경로 이탈 시 추가 개입 |
| 전체 채택 데이터 | 120 | 158,128 | 단계별 누적 사용 |

첫 시도는 BC 2,400회 업데이트 후 개발 평가 0/12회 완주,
교정 데이터 9/32회 채택으로 중단했다. 이 결과와 가중치는
`results/response_learning_attempts/20261204_fast_initial_2400updates/`에 보존했다.

수정한 구조에서는 첫 시도의 가중치와 검증된 데이터를 이어받아 BC 4,800회,
DAgger 방식 교정 학습 1,600회씩 두 차례를 수행했다.
각 단계의 신경망 단독 3바퀴 개발 평가는 모두 0/12회 완주였다.
미리 정한 선택 규칙(완주 횟수 우선, 동률이면 완주 랩타임)으로는 개선이 없어
최초 BC 단계인 stage 0이 최종 파일로 남았다. 즉, 최종 파일이 세 단계 중 마지막 가중치는 아니다.
stage 1·2 가중치와 시험 기록도 원래 모델 폴더에 보존했다.

### 최종 비교

가중치를 먼저 고정한 뒤 새 출발 조건에서 각각 5바퀴 연속 주행을 시험했다.
표의 `완주`는 **한 시험에서 5바퀴를 모두 마친 횟수**다.
각 비교는 출발 위치·방향 및 차량 응답 계수를 동일하게 맞췄다.
평균 랩타임은 완주한 시험만 계산했으며, 실패한 모델의 랩타임은 제시하지 않는다.

| 차량 응답 조건 | 빠른 전문가: 완주 / 평균 랩 | 기존 모델 10: 완주 / 평균 랩 | 새 모델 11: 완주 / 평균 랩 |
|---|---|---|---|
| 학습 응답 계열 변동 확대 | 24/24 · 16.17초 | 15/24 · 23.00초 | 0/24 · 산출 불가 |
| 실측 ERPM 기반 응답 | 12/12 · 15.93초 | 12/12 · 23.16초 | 0/12 · 산출 불가 |
| LiDAR 위치 추정 기반 대안 응답 | 12/12 · 16.33초 | 0/12 · 산출 불가 | 0/12 · 산출 불가 |

모델 11은 총 48회 모두 충돌했다. 일부 시험에서 한 바퀴 이상을 돌았어도
5바퀴 연속 주행에는 실패했다. 전문가 개입이 있었던 데이터 수집의 32/32회,
31/32회 완주를 신경망 단독 완주 성적으로 사용하지 않는다.
실측 기반 응답 계수는 앞선 실험에서 이미 확인한 것으로, 새 실차 측정이나 완전히 새로운 물리 모델은 아니다.

### 확인한 한계와 다음 판단

기록된 전문가 LiDAR를 계속 입력하는 한 학습 에피소드에서, 선택된 모델의
조향/속도 RMSE는 이전 명령을 기록값으로 맞춰줄 때 약 0.0139 rad / 0.089 m/s,
자기 출력으로 이어갈 때 약 0.0206 rad / 0.248 m/s였다.
이는 고정 관측에서의 진단이며, 별도 검증 데이터 성능이나 실제 차량 궤적 오차가 아니다.
작은 모방 오차와 자기 명령에 따른 이력 변화가 누적되고, 벽 간격이 수 cm인 전문가 경로에서
이를 버티지 못할 가능성이 있다. 이 시험만으로 단일 원인을 확정하지 않는다.

가중치 파일의 유한 출력·출력 범위·상태 초기화·CPU/CUDA 계산 일치 검사는 통과했다.
관련 코드 테스트 20개도 통과했다. 이 검사는 주행 성능을 보장하지 않는다.
기존 모델 8·9·10의 가중치와 VESC 캘리브레이션 값은 변경하지 않았다.

`deployment.json`과 최종 보고서에는 `deployment_ready: false`,
`validation_status: failed_closed_loop_validation`을 명시했다.
사용자가 제안한 가변 벽 간격 보정은 아직 구현·적용하지 않았다.
따라서 현재 파일을 ‘빠른 전문가를 성공적으로 복제한 모델’로 취급하거나,
기존 성공한 실차 모델 대신 바로 적용하지 않는다.

## 2026-12-04 학습 중단 복구와 관측 기반 보정 자동 탐색

사용자 보고로 노트북 전원 종료를 확인한 뒤 23:02 KST부터 저장 파일을 점검했다.
기존 모델 8·9·10·11과 VESC 캘리브레이션은 보존했다. 중단된 시도도 삭제하지 않았다.

- 모델 12: 모델 8을 고정한 뒤 별도 신경망 보정층을 PPO로 학습했다.
  114회 업데이트까지 로그가 남았고, 가중치는 100회 단계까지 저장됐다.
  전원 종료 전 GPU 응답 대기가 관찰돼 중단 요청한 상태였으며, 최종 평가는 완료하지 못했다.
  `reports/model12_clearance_rl_attempt_20261204.json`에 기록했다.
- 첫 구조화 탐색: 이전 실행 명령과 기본 모델 출력을 혼용한 선행 보정 구조를 수정하기 위해 중단했다.
  `results/response_learning_attempts/20261204_clearance_search_v1/`에 보존했다.
- 수정된 탐색의 첫 실행은 후보 평가를 시작하기 전 전원이 종료됐다.
  `results/response_learning_attempts/20261204_clearance_search_poweroff_before_generation1/`에 보존했다.
- 23:04:50 KST부터 수정한 탐색을 다시 실행했다. CPU 병렬 계산을 사용하며,
  상태 저장·복원 및 실행 파일 검사 관련 테스트를 포함해 7개 테스트가 통과했다.

### 모델 13의 정확한 의미

`13_rl_cem_qualifying_clearance_8mps_avgpool4_270pts_4frames`는
**기존 모델 8 신경망 + 자동 탐색으로 학습한 9개 보정 계수**를 하나의 TorchScript 파일에 담은 정책이다.
새 심층 신경망 전체를 PPO로 재학습한 모델과 구분한다. 사용한 방법은 CEM 방식의 진화적 정책 탐색이다.
후보 보정 계수를 실제 시뮬레이터에서 실행하고, 충돌·완주·진행 거리·랩타임 결과로 다음 후보를 정했다.

외부 입력은 시간순 LiDAR 4프레임이며, 내부에는 이전 실행 명령과 이전 기본 모델 출력을 저장한다.
지도, 차량 위치, 실제 차량 응답 계수는 실행할 때 입력하지 않는다.
조향 크기·편향·선행 반응, 좌우 거리 균형, 정면 양쪽 공간 차이, 직선·코너 속도 비율과 감속 선행 반응을 조합한다.
같은 파일이라도 라이다에 보이는 벽과 기본 모델의 조향에 따라 **보정량이 달라진다.**
계수 자체는 시뮬레이션 학습이 끝나면 고정되며, 실차 주행 중 가중치를 계속 바꾸는 기능은 아니다.
별도의 외부 벽 간격 보정 프로세스나 응답 보정 JSON은 필요하지 않다.
조향 3.5 rad/s, 명령 가속 3 m/s²·감속 4 m/s² 상한은 명시적 구조 제약이며 자동 학습한 값이 아니다.

### 평가와 재시작

세 가지 기존 실측 기반 응답 가설에서 출발 위치와 응답 계수를 바꾸며 후보를 탐색했다.
각 세대는 24개 후보를 평가하고, 별도 12개 출발 조건의 3바퀴 개발 평가로 배포 후보를 선택한다.
선택 우선순위는 완주 횟수, 완주 시험의 평균 랩타임, 부분 진행 거리다.
최종 5바퀴 평가용 출발 조건은 선택에 사용하지 않는다.
이 응답 가설들은 이전 실험에서 확인한 것이므로, 새로운 실차나 미지의 물리 모델에 대한 검증이라고 부르지 않는다.

탐색 실행 코드는 `search_clearance_policy.py`, 추가 후보 개발 평가는
`validate_clearance_candidates.py`, 결과 그림·실행 검사는 `report_clearance_rl.py`에 있다.
결과 보고서는 프로젝트 최상위의 `reports/model13_clearance_search_20261204.json`이다.

다시 재부팅했을 때는 실행 중인 중복 탐색이 없는지 확인한 뒤 다음 명령으로 마지막 완료 세대부터 이어간다.
인구 수·세대 수·학습 소스가 바뀌면 복원 시 오류를 내므로 다른 실험이 같은 기록에 섞이지 않는다.

~~~bash
cd /home/jiwon/projects/Autonomous-Driving-2026-team2/src/f1tenth
CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python search_clearance_policy.py --resume
~~~

모델 폴더의 `checkpoint.json`에는 완료 세대, 탐색 분포, 난수 상태, 선택 정책의 해시가 들어 있다.
`checkpoint_policies/`에는 대응하는 가중치 사본이 있고, JSON은 임시 파일을 완성한 뒤 교체한다.
실행 기록은 `results/response_learning_logs/model13_search_20261204_after_reboot.log`에 있다.
최종 평가가 모두 통과했는지와 실차 검증 여부는 `sim2real/deployment.json`에서 별도로 확인한다.
현재 기본 실차 설정은 변경하지 않았으며, `agent_model13.yaml`은 예측만 하는 `dry_run: true`가 기본이다.

### 재개 후 최종 결과 (2026-12-04 23:17 KST)

20세대·세대당 24개 후보를 탐색했다. 각 후보를 3개 차량 응답 가설에서 1바퀴씩 시험했으므로
후보 학습용 주행은 1,440회다. 충돌한 시도도 탐색 성적에 포함했다.
별도의 3바퀴 개발 평가에서 선택된 것은 16세대 후보이며, 이 파일을 고정한 뒤 최종 시험을 했다.

아래 표의 완주는 **각 시험에서 5바퀴를 모두 마친 횟수**다.
기준 모델은 모델 8에 동일한 내부 명령 변화율 제한을 적용하고 새 보정 계수를 0으로 둔 정책이다.
기존 외부 응답 보정을 켠 실차 모델 8과 직접 동일시하면 안 된다.

| 최종 조건 | 기준 모델 완주 / 평균 랩 | 모델 13 완주 / 평균 랩 | 빠른 전문가 완주 / 평균 랩 |
|---|---|---|---|
| 기준 ERPM 응답 | 24/24 · 19.97초 | **24/24 · 18.84초** | 24/24 · 15.96초 |
| 3개 응답 가설 및 변동 확대 | 9/24 · 19.33초 | **9/24 · 19.41초** | 21/24 · 16.16초 |

평균 랩타임은 완주한 시험만 계산했다. 기준 ERPM 응답에서는 같은 24개 출발 조건에서
약 **5.66% 단축**됐고, 24회×5바퀴 = **120바퀴를 모두 완료**했다.
40 Hz로 관측한 전체 차체와 벽의 최소 간격은 기준 모델 약 **0.26cm**, 모델 13 약 **7.75cm**였다.
최고 모의 차량 속도는 각각 **5.31 / 5.84 m/s**였다. 모델의 명령 상한 8 m/s가 실제 8 m/s 주행을 의미하지 않는다.

변동 확대 시험에서 두 모델이 모두 완주한 경우는 4쌍이다.
이 4쌍만 비교하면 기준 19.45초, 모델 13 18.78초로 약 3.42% 줄었다.
그러나 전체 완주율은 개선되지 않았으며, 서로 다른 생존 시험의 평균을 비교해 속도 개선을 주장하지 않는다.
**기준 응답에서의 개선은 확인했지만, 응답 변화에 강한 무충돌 정책을 완성하지는 못했다.**
최종 보고서의 `simulation_passed`와 `deployment_ready`는 모두 `false`다.

CPU·CUDA 출력 일치, 명령 범위·변화율, 정지 후 상태 초기화 검사는 통과했다.
벽 간격은 5cm 격자 지도에 대해 40 Hz로 평가한 값이며, 연속 시간의 충돌 방지나 실측 차체 여유를 보장하지 않는다.
같은 기록에서 식별한 응답 가설들이며 타이어 한계, 전류 오류, 배터리·온도 변화까지 재현한 시뮬레이터는 아니다.

결과 그림은 `reports/figures/model13_clearance_rl_20261204.png`,
가중치는 모델 폴더의 `sim2real/driving_policy.ts`, 실행 조건과 검증 상태는 같은 폴더의 `deployment.json`에 있다.

### 추가 평가: 속도 상한 6 / 8 m/s, 연속 10바퀴

사용자의 추가 요구에 따라 속도 상한을 6 m/s와 8 m/s로 나누고,
한 번의 출발에서 충돌·리셋 없이 **10바퀴를 모두 마쳐야 해당 시험을 완주로 인정**한다.
기존 5바퀴 성적은 과거 결과로 보존하며 10바퀴 통과로 바꿔 부르지 않는다.
현재 가중치를 다시 학습하거나 새 결과로 선택하지 않고 고정한 상태에서 비교한다.

- 기준 모델: 모델 8 CNN + 내부 조향 변화율 3.5 rad/s, 가속 3 m/s²·감속 4 m/s².
  학습 보정 계수는 0이다. 실차에서 성공한 외부 응답 보정 적용 모델 8과는 다르다.
- 후보: 선택된 모델 13 파일을 그대로 사용하며, 같은 내부 변화율 제한을 유지한다.
- 두 모델 × 두 속도 상한 × 기준 응답/변동 응답 × 동일한 새 출발 조건 24개 = 192회다.
  출발 시드는 68000–68023이며, 이전 학습·개발·최종 평가 출발 시드와 구분한다.
- 완주율과 랩타임을 함께 보고, 속도 차이는 **같은 조건에서 둘 다 10바퀴를 완주한 시험**으로 계산한다.
  첫 바퀴는 정지 출발을 포함하며, 2–10번째 바퀴의 시간도 별도로 저장한다.
- 6/8은 목표 명령의 **상한**이다. 달성한 실제 모의 차량 최고·평균 속도와 구분한다.
  상한 적용 후 명령을 정책의 내부 이전 명령 메모리에도 반영한다.
- 전 차체와 벽의 충돌 여부는 매 0.025초마다 검사한다. 각 시험의 시간 예산은 600초다.
  예전 환경 기본값 120초는 그대로 두고, 새 평가에서만 `max_steps=24000`으로 지정한다.

실행 및 중단 후 재개 명령은 동일하다. 완료된 각 시험 파일을 검사하고 재사용한다.

~~~bash
cd /home/jiwon/projects/Autonomous-Driving-2026-team2/src/f1tenth
CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python evaluate_clearance_speed_caps.py
~~~

결과 보고서는 `reports/model13_6vs8_10laps_20261204.json`,
그림은 `reports/figures/model13_6vs8_10laps_20261204.png`다.
각 시험의 궤적과 바퀴별 시간, 재개용 상태는
`results/clearance_6vs8_10laps_20261204/`에 저장한다.
이번에는 평가 환경의 제한 시간을 인자로 지정할 수 있도록 소스를 확장했다.
이 변경으로 과거 탐색 실행의 소스 해시와는 달라졌으므로,
이미 완료한 20세대 탐색을 과거 기록에 덧붙여 재개하지 않는다.
당시 소스는 기존 모델 폴더의 `backup/`, 이번 평가 소스는 새 평가 폴더의 `backup/`에 각각 보존한다.

#### 10바퀴 평가 완료: 2026-12-04 23:47 KST

기준 ERPM 응답에서의 결과다. 아래 각 셀의 24/24는 **24번의 시험 모두 각각 10바퀴 완주**를 뜻한다.
평균 랩타임에는 정지 출발 첫 바퀴를 포함하며, 별도 저장된 2–10번째 바퀴 평균은
모델 13의 상한 6에서 18.657초, 상한 8에서 18.637초다.

| 정책 | 명령 속도 상한 | 10바퀴 완주 시험 | 평균 랩타임 | 최고 모의 차량 속도 |
|---|---|---|---|---|
| 기준 모델 8 + 동일 변화율 제한 | 6 m/s | 24/24 | 19.869초 | 5.308 m/s |
| 기준 모델 8 + 동일 변화율 제한 | 8 m/s | 24/24 | 19.869초 | 5.308 m/s |
| 모델 13 | 6 m/s | 24/24 | 18.754초 | 5.603 m/s |
| 모델 13 | 8 m/s | 24/24 | 18.734초 | 5.852 m/s |

모델 13은 기준 모델보다 약 5.61% / 5.71% 빠르다.
그러나 모델 13의 상한만 6에서 8로 높이면 랩당 약 **0.020초, 0.107%**만 줄어든다.
기준 모델의 최고 명령은 5.932 m/s, 모델 13의 상한 8 시험 최고 명령도 6.478 m/s였다.
따라서 현재 정책에서 상한을 더 높이는 것만으로 8 m/s 주행이나 큰 랩타임 단축이 생기지는 않는다.
더 빠르게 하려면 속도 선택과 코너 통과 궤적 자체를 개선하면서 같은 10바퀴 기준을 유지해야 한다.

응답 계수를 바꾼 별도 24개 시험에서는 기준 모델이 두 상한 모두 11/24회,
모델 13이 두 상한 모두 **12/24회**만 10바퀴를 완주했다. 나머지는 충돌이다.
같은 조건에서 기준 모델과 모델 13이 함께 완주한 10쌍만 비교하면,
상한 6에서 19.066→18.309초, 상한 8에서 19.066→18.293초다.
완주하지 못한 시험을 제외한 서로 다른 표본의 평균으로 속도 개선을 주장하지 않는다.
**기준 응답에서 10바퀴 성능은 확인했지만, 응답 변동 조건까지 통과한 모델은 아니다.**
실차 8 m/s 검증은 하지 않았다. 모델 가중치, 기존 배포 기본값, VESC 캘리브레이션은 바꾸지 않았다.
이번 평가의 13개 관련 테스트가 통과했고, 192개 시험의 결과·바퀴별 기록·명령 상한·대응 출발 위치를 확인했다.

### 빠른 완주 모델 개발: 용어와 목표 (2026-12-05)

#### 최종 결과: 모델 24, ResponseSim 목표 통과

**아래 통과 결과는 원본 퀄리파잉 맵의 차량 응답·잡음 시험이다.**
후속 5/10cm 벽 위치 변형 시험에서는 실패가 발견됐다.
이 문서 마지막의 **모델 24 벽 위치 불확실성 추가 검증** 결과와 함께 판단한다.

퀄리파잉 맵에서 **약 15초 랩타임·10바퀴 이상 반복 완주** 목표를 충족했다.
후보를 선택한 뒤 파일을 고정하고 새로운 출발 시드·응답 변동 조합을 사용했다.
아래의 각 24/24는 24번의 시험이 **각각 충돌·중간 리셋 없이 12바퀴를 완주**했다는 뜻이다.
96회 응답/속도 상한 비교와 24회 추가 잡음 시험, 합계 **120회·총 1,440바퀴**를 완료했다.
120회는 한 번의 1,440바퀴 연속 주행이 아니며, 두 속도 상한의 출발 조건은 대응시켜 비교했다.

| 시험 | 명령 속도 상한 | 12바퀴 완주 시험 | 정지 출발 포함 평균 랩 | 2–12번째 랩 평균 | 최고 모의 차량 속도 |
|---|---|---|---|---|---|
| 기본 실측 응답 | 6 m/s | 24/24 | 15.166초 | 15.071초 | 5.633 m/s |
| 기본 실측 응답 | 8 m/s | 24/24 | 14.994초 | 14.897초 | 6.604 m/s |
| 응답 변동 | 6 m/s | 24/24 | 15.097초 | 15.005초 | 6.532 m/s |
| 응답 변동 | 8 m/s | 24/24 | 14.932초 | 14.837초 | 7.471 m/s |
| 응답 변동 + 거리 잡음 σ=8mm | 8 m/s | 24/24 | 14.532초 | 별도 원시 기록 참조 | 7.815 m/s |

명령 상한 6/8 m/s는 달성 속도와 구분한다. 평균 랩은 완주 시간/12로 계산했다.
기본 응답·상한 8에서 이전 모델 13은 같은 24개 출발 모두 완주하며 18.723초였고,
새 모델은 **14.994초로 약 19.92% 단축**했다. 변동 응답에서 모델 13은 두 상한 모두
14/24회만 완주했고, 새 모델은 두 상한 모두 24/24회 완주했다.
새 모델의 일반 응답 변동 시험 최소 차체 여유는 약 1.89cm, 추가 잡음 시험은 약 0.91cm였다.
이는 실차의 벽 여유가 아니다. 타이어 포화·전류 보호·배터리·온도까지 식별한 시뮬레이터가 아니므로
**실차 검증 완료 또는 모든 맵/차량에서의 무충돌 보장으로 해석하지 않는다.**

최종 정책은 **모델 21에서 전체 CNN을 학습한 뒤, 모델 24에서 출력 계수를 자동 선정한 정책**이다.
모델 24의 실제 활성 계수는 조향 목표×1.12, 속도 목표×0.97이며 나머지 잔차 계수는 0이다.
CNN의 주행 판단, 출력 스케일과 내부 명령 변화율 제약을 단일 TorchScript 파일에 담았다.
별도 지도·위치·정답 응답·좌회전 보조·외부 응답 보정 파일을 실행 입력으로 요구하지 않는다.
모델 24 단계에서 CNN 전체를 새로 학습하거나 가변 벽 간격 신경망을 추가했다고 부르지 않는다.

- [최종 정책](results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/driving_policy.ts)
- [최종 수치·구조·검증 요약](../../reports/model24_fast_robust_response_summary_20261205.json)
- [속도·완주·최소 간격 그림](../../reports/figures/model24_fast_robust_response_20261205.png)
- [문제 코너에서 전문가/모델 21/모델 24 비교](../../reports/figures/model24_cold_corner_recovery_20261205.png)
- [12바퀴 전체 영상, 1배속](video/model24_response_sim_12laps_20261205/response_sim_12laps.mp4)
- [정책 실행 조건과 실차 검증 상태](results/imitation/24_model21_neural_steering_recovery_1080_270_8mps_4frames/sim2real/deployment.json)

영상은 최종 기본 응답·상한 8의 완주 시험 중 **중간 랩타임에 해당하는 1개 시험**을 표시한다.
가중치 선택에 사용하지 않았으며, 원래 검증 궤적을 10Hz로 표시한 시뮬레이션 영상이다.
물리/충돌 점검은 40Hz다. 실차 촬영 영상이나 연속 시간 충돌 방지 증명이 아니다.
정책 SHA-256은 `c4bca85e80249821a9f484ec0df7693b17c1887d576d3b2f9c947ed9faaa1063`다.

소프트웨어 검사에서 CPU/CUDA 출력 일치, 실제 입력 간격 20/25/30ms의 내부 변화율 상한,
명령 상한 적용 뒤 내부 기억 반영, 정지·입력 오류·스캔 끊김 뒤 초기화가 통과했다.
관련 코드 테스트 17개도 통과했다. CPU/CUDA 최대 출력 차이는 조향 약 0.000069rad,
속도 약 0.000464m/s였다. 실행 시간 측정은 이 노트북에서 수행했으며 Jetson 성능 측정이 아니다.

아래 명령은 저장된 완료 시험을 검사해 재사용하고, 중단된 시험만 이어서 계산한다.
선택/학습 스크립트를 다시 실행해 고정한 정책을 덮어쓰지 않는다.

~~~bash
cd /home/jiwon/projects/Autonomous-Driving-2026-team2/src/f1tenth
CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python validate_fast_response_candidate.py \
  --model 24 --seed-start 244000 --workers 10

CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python validate_counterexample_lidar_noise.py \
  --model 24 --seed-start 252000 --workers 4
~~~

`agent_model24.yaml`은 예측 확인용 `dry_run: true`, 상한 3m/s로 준비했다.
정책 내부의 조향 3.5rad/s·명령 가속 3m/s²·감속 4m/s² 제한은 유지하며, 외부 속도 제한 처리와
응답 보정은 중복 적용하지 않는다. `simulation_target_passed: true`와
`deployment_ready: false`를 별도로 기록했다. 후자는 이 새 정책으로 실차 검증을 하지 않았다는 뜻이다.


이번 목표는 **실측 응답 시뮬레이터에서 약 15초 랩타임으로 10바퀴 이상 연속 완주하고,
차량 응답이 달라지는 시험도 통과하는 라이다 입력 모델**이다.
속도 명령 상한 6/8 m/s를 모두 평가한다. 상한을 실제 주행 속도로 부르지 않는다.
후보 선택에 사용하지 않은 출발 조건에서 최종 시험을 하며, 최종 시험은 12바퀴로 수행했다.
기본 응답·상한 8에서 평균 랩타임 15.5초 이하를 속도 목표로 삼고,
응답 변동 조건의 완주 횟수도 별도로 공개한다. 실패한 시험을 평균 계산에서 숨겨 성공으로 부르지 않는다.

| 용어 | 이 프로젝트에서의 정확한 의미 |
|---|---|
| 모방학습(IL) | 전문가의 행동을 이용해 정책을 배우는 큰 범주. BC와 DAgger를 포함한다. |
| 행동 복제(BC) | 센서 입력에 대응하는 전문가 명령을 정답으로 삼는 지도학습. 오차가 작아도 직접 여러 바퀴 달릴 때의 완주는 별도 검증이 필요하다. |
| DAgger | 학생이 직접 주행하며 방문한 상태에 전문가 정답을 새로 붙이고, 데이터를 합쳐 반복 학습하는 방법. |
| 강화학습(RL) / CEM | RL은 주행 보상으로 정책을 개선하는 큰 범주. 이번 CEM은 후보 계수를 실제로 달려 평가하는 진화적 탐색이며, BC 지도학습·PPO·SAC와 같은 알고리즘이라고 부르지 않는다. |
| CNN | 라이다의 이웃 거리 패턴을 추출하는 신경망. 카메라 사진이 있어야만 사용하는 것은 아니다. |
| 라이다 1프레임 / 4프레임 | 1프레임은 한 시각의 1080방향 거리 묶음. 여기서는 40Hz로 얻은 과거→현재 4묶음을 사용하므로 첫 묶음과 마지막 묶음은 약 0.075초 차이다. |
| 1080 / 270 분기 | 같은 1080개 입력을 원 해상도로 보는 분기와, 이웃한 각도 4개를 평균해 270개로 보는 분기를 함께 사용한다. 과거 4시각을 평균하는 작업과 다르다. |
| 원본 시뮬레이터 | F1Tenth의 기존 차량 모델을 사용하는 환경. 이번 성능 목표의 최종 판정 환경과 구분한다. |
| 실측 응답 시뮬레이터 (`ResponseSim`) | 실제 rosbag으로 추정한 명령→조향·속도의 이득, 편향, 시간상수, 지연, 변화율 및 유효 횡방향 운동을 `EffectiveResponse`로 반영한 환경. 종전의 real-like 시뮬레이터를 이 이름으로 통일한다. |
| 기준 응답 | 독립 원시 모델 8 ERPM 기록으로 식별한 응답 파라미터. 기준 모델이라는 말과 구분한다. |
| 응답 변동 시험 | 세 가지 기존 식별 가설과 명시된 파라미터 변동을 적용한 시험. 미지의 모든 실차나 모든 트랙을 보장하지 않는다. |
| 전문가 | 지도·차량 위치·실제 시뮬레이션 응답 계수를 사용하는 경로 계획/예측 제어기. 빠르더라도 라이다만 쓰는 학습 모델과 구분한다. |
| 정책(policy) | 센서에서 조향·속도 명령을 결정하는 실행 단위. 신경망·출력 계수·내부 제약을 한 파일에 묶을 수 있다. |
| 이번 비교 정책 | 최종 비교 표의 기존 정책은 모델 13이다. 차량의 기준 응답과 구분한다. |
| 학습 모델/학생 | 시간순 라이다와 자체 내부 기억만으로 조향·속도 명령을 내는 신경망 정책. 실행 시 지도·정답 위치·정답 응답 계수를 넣지 않는다. |
| 목표 명령 | 제어기가 내리는 조향각 rad, 목표 속도 m/s. `speed_limit=8`은 명령의 상한이다. |
| 모의 차량 속도 | 시뮬레이션 차량 상태의 속도. 목표 명령과 다르며, 실차에서 측정한 지면 속도라고 부르지 않는다. |
| 외부 보정 | 신경망 밖에서 별도 응답 JSON이나 좌회전 보조 등으로 명령을 바꾸는 처리. 이번 새 학생들의 기본 비교에는 사용하지 않는다. |
| 내부 학습 보정 | 관측에 따라 달라지는 함수의 계수를 학습하고 정책 파일 안에 함께 저장한 것. 원래 CNN 전체를 새로 학습한 것과는 구분한다. |
| 구조적 명령 제한 | 조향 3.5 rad/s, 명령 가속 3 m/s²·감속 4 m/s²처럼 코드로 정한 변화율 상한. 신경망이 스스로 학습한 값이 아니다. |
| 10바퀴 완주 | 한 출발에서 충돌·중간 리셋 없이 10바퀴 이상 진행. 출발을 바꿔 1바퀴씩 10번 돈 것과 다르다. |
| 평균 랩타임 | 완주한 시험의 총 주행 시간/바퀴 수. 정지 출발을 포함한 값과 2번째 이후 바퀴 평균을 구분해 기록한다. |

ResponseSim은 실차 응답의 **근사 모델**이며 디지털 트윈으로 검증된 것은 아니다.
ERPM은 바퀴 미끄러짐이나 지면 속도의 정답 센서가 아니고, 타이어 마찰 포화·전류 보호·배터리·온도 변화까지 식별하지 않았다.
지도는 5cm 격자이며 차체 0.57×0.29m를 40Hz로 검사한다. 연속 시간 충돌 방지 증명은 아니다.
VESC 캘리브레이션 및 실차 기본 배포 설정은 이 개발로 변경하지 않는다.

#### 논문에서 검토한 방법과 실제 적용 범위

관련 분야 전체 논문을 빠짐없이 조사했다고 주장하지 않는다.
직접 관련된 1차 문헌을 넓게 검색하고, 아래 12편의 PDF를 확보해 방법을 검토했다.
다운로드 URL과 SHA-256은 `reports/research/fast_robust_20261205/sources.json`에 보존한다.

| 문헌 | 이 프로젝트에서의 적용/판단 |
|---|---|
| [DAgger, Ross et al., 2011](https://proceedings.mlr.press/v15/ross11a.html) | 학생이 방문한 상태에서 전문가를 질의하고 데이터를 누적한다. 학생의 실패한 주행도 충돌 전 유효 상태의 전문가 질의를 보존한다. 이를 검증된 전문가 완주 데이터라고 잘못 부르지 않는다. |
| [Learning by Cheating, Chen et al., 2019](https://proceedings.mlr.press/v100/chen20a/chen20a.pdf) | 지도·상태를 아는 전문가와 라이다 학생을 분리하고, 제어 명령 외에 지역 전방 궤적을 보조 감독 신호로 사용한다. 원 논문의 영상/도심 주행 구현을 그대로 재현한 것은 아니다. |
| [Learning High-Speed Flight in the Wild, Loquercio et al., 2021](https://arxiv.org/abs/2110.05113) | 감각 입력에서 전방 궤적을 배우는 아이디어와 시뮬레이션 센서 교란을 검토했다. 비행체 궤적 제어기를 차량에 그대로 넣지 않았다. |
| [DART, Laskey et al., 2017](https://proceedings.mlr.press/v78/laskey17a.html) | 전문가 주행에 작은 상관 잡음을 넣어 복구 상태를 수집한다. 잡음 공분산을 원 논문처럼 최적화하지 않았으므로 DART 완전 재현이라고 부르지 않는다. |
| [RMA, Kumar et al., 2021](https://arxiv.org/abs/2107.04034) | 모델 15에서 감각/이전 명령의 인과적 GRU 기억으로 운동 상태·응답 계수를 보조 추정한다. 원래 RMA의 강화학습 기본 정책을 복제한 것이 아니라 지도학습 기반 변형이다. |
| [Trajectory-aided Learning, Evans et al., 2023](https://arxiv.org/abs/2306.07003) | 빠른 속도 계획과 레이스라인 정보의 학습 활용을 검토했다. 현재 궤적 보조 감독을 원 논문의 TD3 보상과 동일한 알고리즘으로 부르지 않는다. |
| [Asymmetric Actor Critic, Pinto et al., 2018](https://www.roboticsproceedings.org/rss14/p08.pdf) | 학습 중 특권 상태를 사용할 수 있어도 실행 정책에는 넣지 않아야 한다는 구분을 확인했다. 이번 지도학습 모델을 actor-critic 강화학습이라고 부르지 않는다. |
| [FastRLAP, Stachowicz et al., 2023](https://proceedings.mlr.press/v229/stachowicz23a.html) | 표상 학습과 실제 결과를 통한 개선, 시연 데이터 활용을 검토했다. 현재 실차 온라인 강화학습은 수행하지 않는다. |
| [Drive Fast, Learn Faster, Hildisch et al., 2025](https://arxiv.org/abs/2505.07321) | 잔차 정책과 지연된 실패의 학습 활용을 검토했다. 현재 보정 계수 탐색은 CEM이며, 원 논문의 실차 비동기 SAC/HDRA를 그대로 실행한 것은 아니다. |
| [TraD-RL, Leng et al., 2026](https://arxiv.org/abs/2603.05842) | 최소 곡률 경로·속도 계획과 단계별 학습을 검토했다. 실측 응답 근사 모델에는 식별된 타이어 한계가 없으므로, 원 논문의 타이어 기반 횡슬립/요율 제약을 검증 없이 실차 한계로 취급하지 않는다. |

| [EPOpt, Rajeswaran et al., 2017](https://arxiv.org/abs/1610.01283) | 평균 성능과 응답별 최악 성능을 구분하는 모델 앙상블/CVaR 방법을 추가 검토했다. 이번 CEM·DAgger 실패 재학습을 원 논문의 CVaR 정책 경사나 베이지안 모델 적응을 구현한 것으로 부르지 않는다. |
| [MEGA-DAgger, Sun et al., 2024판](https://arxiv.org/abs/2303.00638) | 불완전 전문가의 실패 전 데이터 오염과 유사 관측의 상충 제어 라벨 문제를 추가 검토했다. 현재 차체 여유 기반 데이터 필터는 원 논문의 CBF 필터·코사인 유사도 라벨 선택을 완전히 재현한 것이 아니다. |

경로 최적화는 [Heilmeier et al.의 최소 곡률 계획](https://doi.org/10.1080/00423114.2019.1631455)과
[CHOMP의 거리장 기반 궤적 최적화](https://personalrobotics.cs.washington.edu/publications/zucker2013chomp.pdf)도 참고했다.
이번 구현은 PyTorch 자동미분·거리장·전 차체 점검을 사용하는 자체 변형이며, 원 논문의 QP/자연경사법을 그대로 재현한 것은 아니다.

#### 실험들을 구분하는 방법

| 실험 | 실제로 바뀌는 것 |
|---|---|
| 모델 14 | 기존 CNN을 전체 미세조정. 최종 제한 명령 대신 **제한 전 목표 명령**을 감독하고, 전방 7개 경로점·운동 상태를 함께 학습. 유효한 DAgger 실패 전 질의도 보존. |
| 모델 15 | 모델 14 지각기를 고정하고 GRU 기억·운동/응답 추정·명령 예측층을 학습. 지도학습 기반 RMA 변형. |
| 모델 16 | 모델 14 CNN을 고정하고 라이다 거리·예측 경로·이전 기본 출력에 따른 보정 계수 10개를 CEM으로 탐색. 새 CNN 전체를 재학습한 것으로 부르지 않음. |
| 새 전문가 | 더 완만한 경로와 좌우 경로 선택·곡률 피드백을 갖춘 예측 제어기. 지도·정답 상태·응답을 사용하는 특권 전문가. |
| 모델 17 | 새 전문가를 대상으로, **1080개 원 해상도 분기와 270개 광역 분기**를 함께 쓰는 CNN을 미세조정. 외부 입력은 두 분기 모두 같은 1080개 라이다 4프레임. |

개발 중 최초 속도 개선: 모델 14가 기본 응답 개발 시험 6회 중 4회에서 10바퀴를 완주했고,
완주한 시험 평균은 15.042초였다. 응답 변동에서는 2/6회만 완주했으므로 성공 모델로 승인하지 않았다.
새 특권 전문가는 개발 시험 6회 모두 각각 10바퀴를 완주했고 평균 14.858초였다.
이 값들은 개발 성적이다. 라이다 학생이 같은 최종 성적을 냈다는 의미도, 실차 검증 결과도 아니다.

프로세스 로그는 `results/response_learning_logs/`, 학습 데이터·옵티마이저·난수 상태·단계별 정책은
각 모델의 `results/imitation/` 폴더에 보존한다. 중단한 시도도 삭제하지 않고 별도로 남긴다.

#### 독립 시험에서 발견한 실패와 추가 학습의 구분

모델 17의 3번째 DAgger 단계는 개발용 기본 응답·변동 응답에서 각각 6/6회,
각 시험 10바퀴를 완주했다. 평균은 각각 14.805 / 14.501초였다.
그 뒤 후보를 고정하고 새 출발 시드 164000–164023에서 12바퀴씩 시험했다.
이때 기본 응답은 속도 상한 6/8 모두 24/24회 통과했으나,
변동 응답은 두 상한 모두 **21/24회** 통과했다.
별도의 시드 172000–172023에 거리 잡음 표준편차 8mm를 추가한 시험도 21/24회였다.
따라서 개발 성적만으로 강건성 목표를 달성했다고 판단하지 않는다.

전체 시험 보고서는 `reports/model17_response_sim_final12laps_20261205.json`,
거리 잡음 시험은 `reports/model17_lidar_noise12laps_20261205.json`에 있다.
이전 모델 13도 같은 출발 조건·응답·속도 상한에서 함께 시험했다.

추가 시도는 다음처럼 구분한다.

- 모델 18: 모델 16의 고정된 보정 후보 480개를 어려운 개발 조건 두 개에서 각각 10바퀴씩 시험했다.
  두 조건을 동시에 통과한 후보가 없어서, 960개 시험을 보존하고 후속 전체 비교를 중단했다.
  배포용 최종 모델 파일을 만들지 않았다.
- 모델 19: 모델 17 CNN을 고정하고, 모델 17이 실패한 상태에서 관측별 보정 계수 10개를 다시 탐색한다.
  라이다 거리, 예측 전방 경로, 이전 기본 출력으로 보정량이 달라지며 외부 지도나 정답 위치를 입력하지 않는다.
  이 단계에서 CNN 전체를 새로 학습한 것으로 부르지 않는다.

실패 상태는 차량 상태뿐 아니라 **액추에이터 지연 이력, 실제 선택 명령, 라이다 4프레임,
센서 난수 상태**까지 저장했다. 원래 명령을 이어 넣으면 원래 충돌과 동일한 궤적이 나오는지 검증했다.
실패 9개와 정상 비교 상태 3개에서 이어 달리기 재현 검사가 통과했다.
저장 상태는 **학습 효율을 위한 지역 시험**이며, 이것을 10바퀴 완주 성적으로 계산하지 않는다.

모델 19에는 모델 17의 최종 시험 실패를 학습 자료로 사용했으므로,
시드 164000/172000 계열은 더 이상 모델 19의 독립 시험 자료가 아니다.
모델 19의 개발 시드는 181000 계열, 다음 독립 최종 시험은 184000 계열로 분리한다.
관련 구현은 `capture_response_counterexamples.py`, `utils/response_counterexamples.py`,
`search_counterexample_policy.py`이며 지역 상태와 검증 기록은
`results/response_counterexamples_model17_20261205/`에 있다.


추가 학습과 대조 실험(진행 기록):

- 모델 20: 모델 17의 CNN 전체를 추가 학습했다. 실패 직전 상태 12개에서 거리 잡음을 달리한
  72개 지역 복구 질의를 수집하고, 기존 전체 트랙 데이터와 섞어 3,000회 갱신했다.
  전문가 계획에서만 여유를 3cm 더 두었으며, 실제 충돌 지도·차체·응답은 변경하지 않았다.
  새 개발 시험은 기본 6/6회·15.008초, 응답 변동 4/6회였다. 아직 강건성 조건을 충족하지 않는다.
- 모델 21: 지역 실패 장면 외에 전체 트랙을 직접 달리는 DAgger 질의를 추가한다.
  단계당 48개 출발/응답 조건, 일부 입력에 8mm 거리 잡음, 어려운 개발 출발 자세를 포함한다.
  해당 개발 출발 자세는 이제 학습에 노출됐으므로 별도 독립 시험으로 취급하지 않는다.
  실행 코드는 `train_adversarial_multiscale_policy.py`다.
- 모델 22 대조 시도: 모델 19를 고정한 채 출발 직후 가속 상한만 낮추는 구조를 시험했다.
  초기 가속/지속 시간을 달리한 10개 후보 모두 같은 개발 코너에서 실패했다.
  단순 출발 가속 제한만으로 해결되지 않아 중단했으며, 배포 성공 모델로 분류하지 않는다.
  이는 신경망을 새로 학습한 실험이 아니라 명시적 구조 제한을 비교한 대조 실험이다.

모델 21의 새 독립 최종 출발 시드는 214000–214023, 추가 거리 잡음 시험은
222000–222023으로 예약했다. 최종 정책을 먼저 고정한 뒤 각 출발에서 12바퀴를 시험한다.
추가 학습에 사용한 이전 최종 시험을 다시 독립 검증 결과로 부르지 않는다.


후속 후보의 의미:

- 모델 23은 모델 21의 지각·조향 부분을 그대로 고정하고, 속도 출력층의 129개 신경망
  파라미터만 추가 학습했다. 전문가 속도보다 빠른 예측 오차를 2/4/8배로 벌점화했다.
  기본 응답 평균은 각각 약 15.16/15.50/15.88초였으나, 세 경우 모두 변동 응답은 5/6회만 완주했다.
  속도 손실 가중치만으로 해결됐다고 부르지 않는다.
- 모델 24는 CNN 전체를 학습한 모델 21을 바탕으로 64개 조향 이득·선행량·속도 계수 조합을
  실제 ResponseSim에서 비교했다. 선택된 것은 **조향 목표×1.12, 속도 목표×0.97**이며,
  나머지 보정 계수는 0이다. 벽 거리별 가변 보정층이 자동으로 생겼다고 부르지 않는다.
  CNN의 공간 판단과 이 두 출력 계수를 하나의 TorchScript 파일에 넣었다.
  이 단계에서 CNN 전체를 새로 학습한 것은 아니며 VESC 캘리브레이션도 바꾸지 않았다.
  개발용 12조건 모두 각각 10바퀴를 완주했고 기본/변동 응답 평균은 15.015/14.874초였다.

모델 24의 파일은 개발 선택 뒤 고정했다. 독립 최종 출발은 244000–244023,
별도의 8mm 라이다 잡음 시험은 252000–252023이다. 두 시험 모두 각 출발에서 12바퀴를
진행하며, 이전 모델 17의 실패 시드를 독립 검증 자료로 재사용하지 않는다.
`selection.json`은 선택 당시의 불변 기록이고, 최종 검증 상태는 `sim2real/deployment.json`과
프로젝트 `reports/`의 최종 보고서를 기준으로 확인한다.

Git에 포함하도록 연 것은 선택된 모델 24의 정책·선택/실행 기록뿐이다.
수GB의 후보 집단·학습 데이터·옵티마이저는 이 노트북의 `results/`에 보존한다.
이번 작업에서 커밋·푸시나 Jetson 실행은 아직 수행하지 않았다.

### 모델 24 벽 위치 불확실성 추가 검증 (2026-12-05)

**결론: 시험한 5cm 국소 변형은 통과했지만, 5~10cm 벽 변화 전체에 강건하다고 판정할 수 없다.**
모델 24 정책 파일을 고정하고 ResponseSim에서 새 벽 위치를 라이다와 충돌 판정에 동시에 반영했다.
원본 맵 대조군 1개, 5cm 변형 7개, 10cm 변형 7개, 총 15개 맵을 시험했다.
정책·원본 지도·VESC 설정·검증 중 소스·생성한 시험 맵의 해시 불변 검사가 모두 통과했다.

각 회차는 정지 출발 뒤 **중간 리셋 없이 10바퀴**를 요구한다. 속도 상한 6/8m/s,
시드 266000–266005의 같은 출발 위치를 모든 맵에 대응시켰다.
기본 응답 6회와 세 실측 응답 계열의 가정된 변동·8mm 표준편차 거리 잡음을 조합한 6회로,
각 맵·속도 상한마다 12회, 합계 **360회**를 수행했다.

| 맵 조건 | 상한 6m/s에서 10바퀴 완주 | 상한 8m/s에서 10바퀴 완주 |
|---|---|---|
| 원본 맵 | 12/12 | 12/12 |
| 5cm 국소 변형 6종 | 72/72 | 72/72 |
| 10cm 국소 변형 6종 | 66/72 | 67/72 |
| 벽당 최대 5cm 안쪽 이동 | 0/12 | 0/12 |
| 벽당 최대 10cm 안쪽 이동 | 0/12 | 0/12 |

전체 301/360회 완주, 59회 충돌 판정 종료였다. 완주한 시험의 정지 출발 포함 평균은
14.925초, 첫 바퀴를 제외한 평균은 14.807초다. 이 평균은 실패를 제외한 값이며,
변형 맵에서도 같은 속도로 안전하게 달린다는 근거로 단독 사용하지 않는다.
10바퀴 완주 시험 301개와 실패 전 완료한 바퀴를 합쳐 총 3,046바퀴가 기록됐다.
360회가 하나의 연속 주행이거나 서로 독립적인 실차 성공 확률 표본이라는 뜻은 아니다.

국소 변형은 좌측 코너의 x방향 ±이동, 우측 코너의 y방향 ±이동, 여러 벽의 x/y방향
공간적으로 연속된 이동이다. 10cm 국소 변형 실패 11건은 우측 코너 y+ 조건에 집중됐다.
일부는 약 9.46바퀴 뒤에 실패했으며, 최고속도 상한 6으로만 낮춰도 모두 해결되지는 않았다.
안쪽 이동은 양측 벽에 적용하므로 통로 폭 감소량은 벽당 이동량의 최대 두 배다.
이는 다른 팀이 일부 벽만 건드린 상황보다 보수적인 폭 감소 시험이다.
원본 지도에 있는 작은 점유점도 장애물로 유지했고, 안쪽 이동 시험에서는 통로 안의
작은 점유 형상도 확대될 수 있다. 실측으로 확인한 물리적 벽만 움직인 정답 지도가 아니므로,
이 실패 횟수를 실차 충돌 횟수나 실차 성공 확률로 옮겨 해석하지 않는다.

지도 해상도는 원본과 같은 5cm다. 대각선 격자 모서리 때문에 지정 이동량을 넘는 편집은
주행 전에 되돌리고, 경계 선분을 1/4 간격으로 보간한 대칭 Hausdorff 거리로
각 맵의 경계 변화가 지정 5/10cm 이내인지 감사했다. 이는 연속 공간의 수학적 안전 증명은 아니다.
원본 중심선 표본은 모든 변형에서 점유되지 않은 같은 연결 공간 안에 남았다.
이 검사는 길이 완전히 끊기지 않았다는 확인이며, 차량의 동역학적 통과 가능성 증명은 아니다.
중심선은 대응 출발·랩 계수에만 사용하며 모델의 실행 입력으로 제공하지 않는다.

충돌 규칙은 이전 검증과 같은 **기존 시뮬레이터의 임박 충돌(TTC) 판정 또는
0.57×0.29m 차체의 점유 격자 접촉**, 40Hz다. TTC 판정은 실제 차체가 닿기 전에
발생할 수도 있다. 또한 원래 시뮬레이터가 종료 시 속도와 yaw를 함께 0으로 만들기 때문에,
종료 후 자세의 벽 간격만 보고 실제 접촉 여부를 판단하지 않는다.
별도 관찰용 재현에서 판정 직전 자세를 보존하고, 원래 궤적·종료 시점·결과가 동일한지 확인한다.
이 추가 관찰은 원래 충돌 규칙을 해제하거나 실패를 성공으로 바꾸지 않는다.
59건 모두 원래 궤적과 결과가 정확히 재현됐으며, 종료 순간 차체 접촉 확인은 20건,
접촉 전 TTC 판정은 39건이었다. 후자에서 판정을 무시하고 계속 달렸을 때 실제로
회피했을지는 시험하지 않았으므로, 59건을 모두 물리적 접촉이라고 부르지는 않는다.

- [전체 결과와 대응 조건](../../reports/model24_map_geometry_20261205.json)
- [판정 직전 자세로 구분한 실패 재현](../../reports/model24_map_geometry_failure_audit_20261205.json)
- [변형 맵 15개 비교](../../reports/figures/model24_map_geometry_variants_20261205.png)
- [맵별 완주율·랩타임](../../reports/figures/model24_map_geometry_results_20261205.png)
- [실패 코너와 원본/변형 궤적 비교](../../reports/figures/model24_map_geometry_failures_20261205.png)
- [고정한 시험 프로토콜과 맵 파일](../../reports/data/model24_map_geometry_20261205/protocol.json)

재현 명령(노트북의 `src/f1tenth`에서 실행):

```bash
CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python validate_map_geometry.py --workers 8

CUDA_VISIBLE_DEVICES='' KMP_AFFINITY=disabled OMP_PROC_BIND=false \
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
/home/jiwon/venv/torch210/bin/python audit_map_geometry_failures.py --workers 4

/home/jiwon/venv/torch210/bin/python report_map_geometry.py
```

중단 후 같은 명령을 실행하면 저장된 회차를 검증해 이어 간다. 프로토콜·정책·시험 소스가
달라진 캐시를 합치지는 않는다. 추가한 검증 관련 테스트 4개가 통과했다.
이번에는 신경망을 재학습하지 않았으며 실차 주행도 아직 수행하지 않았다.
