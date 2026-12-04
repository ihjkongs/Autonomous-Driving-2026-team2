"""ROS-free, read-only bag source and a strict monitor replay topic allowlist."""
from pathlib import Path
from contextlib import closing
import sqlite3

import yaml


REPLAY_TOPICS = {
    '/scan': '/scan', '/odom': '/odom', '/tf': '/tf', '/tf_static': '/tf_static',
    '/sensors/core': '/sensors/core',
    '/drive': '/track_monitor/recorded_drive',
    '/agent/prediction': '/track_monitor/recorded_prediction',
}


def keep_transform(parent, child):
    return (parent.strip('/'), child.strip('/')) in {
        ('odom', 'base_link'), ('base_link', 'laser')}


class BagSource:
    def __init__(self, directory):
        self.directory = Path(directory).expanduser().resolve()
        metadata = self.directory/'metadata.yaml'
        if not metadata.is_file():
            raise ValueError('Expected a rosbag2 directory containing metadata.yaml')
        info = yaml.safe_load(metadata.read_text())['rosbag2_bagfile_information']
        if info['storage_identifier']!='sqlite3':
            raise ValueError('This player supports SQLite3 ROS2 bags only')
        self.files = [(self.directory/p).resolve() for p in info['relative_file_paths']]
        if not self.files or any(p.parent!=self.directory or not p.is_file() for p in self.files):
            raise ValueError('Missing or invalid bag database paths')
        bounds = []
        self.types = {}
        for path in self.files:
            with closing(self.connection(path)) as con:
                bounds.append(con.execute('select min(timestamp),max(timestamp) from messages').fetchone())
                for name, typename in con.execute('select name,type from topics'):
                    if name in REPLAY_TOPICS:
                        if name in self.types and self.types[name]!=typename:
                            raise ValueError('Inconsistent message type across bag files')
                        self.types[name] = typename
        self.start = min(a for a,b in bounds if a is not None)
        self.end = max(b for a,b in bounds if b is not None)
        if '/scan' not in self.types or '/tf' not in self.types:
            raise ValueError('Localization replay requires /scan and /tf')

    @staticmethod
    def connection(path):
        return sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)

    def messages(self):
        previous = None
        for path in self.files:
            con = self.connection(path)
            try:
                ids = {i:n for i,n in con.execute('select id,name from topics') if n in REPLAY_TOPICS}
                placeholders = ','.join('?' for _ in ids)
                if not placeholders:
                    continue
                query = 'select topic_id,timestamp,data from messages where topic_id in (%s) order by timestamp,id' % placeholders
                for tid, stamp, payload in con.execute(query, list(ids)):
                    if previous is not None and stamp<previous:
                        raise ValueError('Bag database time ranges overlap or are out of order')
                    previous = stamp
                    yield stamp, ids[tid], payload
            finally:
                con.close()
