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
