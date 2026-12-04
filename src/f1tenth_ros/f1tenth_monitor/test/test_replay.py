from pathlib import Path
import sqlite3

import pytest
import yaml

from f1tenth_monitor.bag import BagSource, REPLAY_TOPICS, keep_transform
from f1tenth_monitor.core import MonitorState
from f1tenth_monitor.preview import Replay


def test_fractional_replay_intervals_accumulate_and_pause(map_data,wall_points):
    frames=[dict(t=t,pose=[t,0,0],points=wall_points.tolist()) for t in [0.,.1001,.2002,.3003]]
    replay=Replay(MonitorState(map_data),dict(schema='f1tenth-monitor-replay-v1',frames=frames))
    replay.tick(.1);replay.tick(.1)
    assert replay.index==1
    replay.control({'action':'pause'});replay.tick(10.)
    assert replay.index==1
    replay.control({'action':'play'});replay.tick(.11)
    assert replay.index==3 and replay.paused
    replay.control({'action':'restart'});replay.tick(0.)
    assert replay.index==0 and not replay.paused
    with pytest.raises(ValueError):
        replay.control({'action':'rate','value':100})


def test_bag_replay_allowlist_renames_drive_and_excludes_old_localization(tmp_path):
    db=tmp_path/'bag_0.db3'
    c=sqlite3.connect(db)
    c.executescript('create table topics(id integer,name text,type text);create table messages(id integer,topic_id integer,timestamp integer,data blob);')
    names=['/scan','/tf','/drive','/commands/motor/speed','/initialpose','/track_monitor/amcl_pose']
    for i,name in enumerate(names):
        c.execute('insert into topics values(?,?,?)',(i,name,'test_msgs/msg/Fake'))
        c.execute('insert into messages values(?,?,?,?)',(i,i,100+i,b'data'))
    c.commit();c.close()
    (tmp_path/'metadata.yaml').write_text(yaml.safe_dump(dict(rosbag2_bagfile_information=dict(
        storage_identifier='sqlite3',relative_file_paths=['bag_0.db3']))))
    source=BagSource(tmp_path)
    assert [name for _,name,_ in source.messages()]==['/scan','/tf','/drive']
    assert REPLAY_TOPICS['/drive']=='/track_monitor/recorded_drive'
    assert '/drive' not in REPLAY_TOPICS.values()
    assert keep_transform('odom','base_link')
    assert keep_transform('/base_link','/laser')
    assert not keep_transform('map','odom')
    assert not keep_transform('map','base_link')
