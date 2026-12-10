External racing / Team2 independent field trial
==============================================

Branch: trial/external-racing-20261211
Do not merge this independent project tree into main as a vehicle update.
The original main worktree and its uncommitted edits are preserved separately.

Start with docs/FIELD_TEST_KO.txt and docs/start_position.png.

Upstream bundle: December 11 ros2_ws archive; policy v10b checkpoint2343,
119 inputs, BC/DAgger plus PPO residual, paired v10 racing line and 1207 SLAM hits.
This is not Team2 model10 and does not replace model26.

ros2_ws/                  Independent workspace and upstream project
ros2_ws/src/external_racing_trial/  Separate ROS adapter and command gate
trial_configs/            Explicit Team2 calibration and trial choices
trial_tools/trial.sh      Clean-environment setup/build/check/drive/record/keyboard
fixtures/                 Fixed real-input replay and provenance
provenance/               Original ZIP identity and original file hashes
tests/                    Stop/arming, adapter and model-contract verification
reports/                  Laptop validation; Jetson checks are generated locally

Upstream learning, inference, map and localizer code stays unchanged. An
independent process gates /drive and requires explicit L, fresh keyboard/core/
prediction messages, matching actual driver parameters and stable localization.

ROS speed gain3350, offset0; servo gain1, offset0.512. The upstream real-speed
interpretation2950 is retained explicitly, not adopted as a new calibration.
Target cap3 means ROS speed cap2.64179 and ERPM cap8850. Target cap8 means
ROS speed cap7.04478 and ERPM cap23600. Neither label proves actual ground speed.

Model dynamics are those of the supplied project (training accel5/brake6,
speed-dependent steering); no model26 correction or extra driving acceleration
limiter is silently added. Stops intentionally override the model output.

This preparation does not establish real driving performance. Laptop fixed-input
replay does not establish Jetson40Hz timing or ten-lap collision-free completion.
