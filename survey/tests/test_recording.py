"""Check that missing or finalized recordings cannot enable the keyboard flow."""
import importlib.util
from pathlib import Path
import sqlite3

import pytest

spec = importlib.util.spec_from_file_location('survey_field', Path(__file__).parents[1]/'tools/field.py')
field = importlib.util.module_from_spec(spec)
spec.loader.exec_module(field)


@pytest.mark.parametrize('after', [{}, {'/scan': 80}, {'/scan': 80, '/sensors/core': 0},
                                   {'/scan': 60, '/sensors/core': 30}])
def test_missing_or_stopped_topic_prevents_start(after):
    with pytest.raises(ValueError, match='not growing'):
        field.verify_record_growth({'/scan': 60, '/sensors/core': 20}, after)


def test_counts_are_read_from_actual_messages_and_do_not_modify_database(tmp_path):
    db = tmp_path/'survey_0.db3'
    with sqlite3.connect(db) as c:
        c.executescript('CREATE TABLE topics(id INTEGER PRIMARY KEY,name TEXT);'
                        'CREATE TABLE messages(topic_id INTEGER);'
                        "INSERT INTO topics VALUES(1,'/scan'),(2,'/sensors/core');"
                        'INSERT INTO messages VALUES(1),(1),(2);')
    before = db.read_bytes()
    first = field.bag_counts(tmp_path)
    assert dict(first) == {'/scan': 2, '/sensors/core': 1}
    assert db.read_bytes() == before
    with sqlite3.connect(db) as c:
        c.execute('INSERT INTO messages VALUES(1)')
        c.execute('INSERT INTO messages VALUES(2)')
    field.verify_record_growth(first, field.bag_counts(tmp_path))


def test_waits_for_policy_publisher_before_querying_parameters(monkeypatch):
    monkeypatch.setattr(field, 'agent_processes', lambda: [dict(pid=123, ppid=1, state='S')])
    class AgentGraph:
        publishers = 0
        def count_publishers(self, topic):
            assert topic == '/drive'
            return self.publishers
    node = AgentGraph()
    calls = []
    def spin(n, timeout_sec):
        calls.append(n)
        if len(calls) == 3:
            n.publishers = 1
    field.wait_for_agent_ready(node, spin)
    assert len(calls) == 3


def test_suspended_agent_reports_state_instead_of_suggesting_another_launch(monkeypatch):
    monkeypatch.setattr(field, 'agent_processes', lambda: [dict(pid=123, ppid=1, state='T')])
    with pytest.raises(ValueError, match='suspended'):
        field.wait_for_agent_ready(None, None)


def test_duplicate_drive_publishers_are_rejected(monkeypatch):
    monkeypatch.setattr(field, 'agent_processes', lambda: [])
    class AgentGraph:
        def count_publishers(self, topic):
            return 2
    with pytest.raises(ValueError, match='More than one'):
        field.wait_for_agent_ready(AgentGraph(), None)
