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
