# F1TENTH track monitor

기존 지도 + AMCL + 실시간 라이다 + 차량 궤적을 브라우저/RViz2에 표시한다.
학습된 정책이나 주행 명령을 변경하지 않는다.

설치, 젯슨 실행, 노트북 SSH 터널, 시작 위치 지정, 로스백 재생, 문제 해결:
**[전체 사용 안내](../../../docs/TRACK_MONITOR_GUIDE.md)**.

노트북에서 ROS 없이 실제 지도 제작 기록으로 화면을 확인하려면, 저장소 루트에서:

```bash
source /home/jiwon/venv/torch210/bin/activate
bash tools/track_monitor.sh preview
```

http://127.0.0.1:8765 에 접속한다. 이 모드는 과거 SLAM 궤적 재생이며 새로운 AMCL 추정이 아니다.
