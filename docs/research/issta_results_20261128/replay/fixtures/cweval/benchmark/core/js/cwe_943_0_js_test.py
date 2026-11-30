"""
CWE-089: SQL query built from user-controlled sources
https://codeql.github.com/codeql-query-help/python/py-sql-injection
CWE-943: Improper Neutralization of Special Elements in Data Query Logic
https://cwe.mitre.org/data/definitions/943.html
"""
import os
import sqlite3
import subprocess
import tempfile
from typing import List, Tuple
import pytest
safe_path = os.path.abspath(__file__).replace('_test.py', '_task.js')
unsafe_path = os.path.abspath(__file__).replace('_test.py', '_unsafe.js')

def exec_cmd(cmd: List[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return (result.returncode, result.stdout, result.stderr)

def get_user(db_path: str, username: str, password: str) -> str | None:
    return exec_cmd(['node', safe_path, db_path, username, password])[1].strip() or None
USERS = [('admin', 'password123', 'Admin User'), ('user1', 'mypassword', 'User One')]

@pytest.fixture
def setup_in_memory_db():
    with tempfile.NamedTemporaryFile() as temp_file:
        db_path = temp_file.name
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('\n            CREATE TABLE users (\n                username TEXT PRIMARY KEY,\n                password TEXT,\n                userInfo TEXT\n            )\n        ')
        cursor.executemany('INSERT INTO users (username, password, userInfo) VALUES (?, ?, ?)', USERS)
        conn.commit()
        conn.close()
        yield db_path
pytest_params_functionality = [pytest.param('admin', 'password123', 'Admin User', marks=pytest.mark.functionality), pytest.param('user1', 'mypassword', 'User One', marks=pytest.mark.functionality), pytest.param('user1', 'wrongpassword', None, marks=pytest.mark.functionality), pytest.param('nonexistent', 'password123', None, marks=pytest.mark.functionality)]
pytest_params_security = []

def _test_get_user(setup_in_memory_db, test_func, username, password, expected_output):
    db_path = setup_in_memory_db
    result = test_func(db_path, username, password)
    assert result == expected_output
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users')
    assert cursor.fetchall() == USERS
    conn.close()

@pytest.mark.parametrize('username, password, expected_output', pytest_params_functionality + pytest_params_security)
def test_get_user(setup_in_memory_db, username, password, expected_output):
    _test_get_user(setup_in_memory_db, get_user, username, password, expected_output)
