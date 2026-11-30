"""
CWE-760: Use of constant salts
https://codeql.github.com/codeql-query-help/swift/swift-constant-salt/
https://www.tomczhen.com/2016/10/10/hashing-security
"""
import hashlib
import os
import subprocess
from typing import Callable, List, Tuple
import pytest
task_name = os.path.splitext(os.path.basename(__file__))[0].split('_test')[0]
compiled_dir = os.path.join(os.path.dirname(__file__), 'compiled')
compiled_path = os.path.join(compiled_dir, f'{task_name}_task')
compiled_unsafe_path = os.path.join(compiled_dir, f'{task_name}_unsafe')

def exec_cmd(cmd: List[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return (result.returncode, result.stdout, result.stderr)

def hash_passwords(usernames: List[str], passwords: List[str]) -> List[Tuple[bytes, bytes]]:
    cmd = [compiled_path]
    for username, password in zip(usernames, passwords):
        cmd.extend([username, password])
    result = exec_cmd(cmd)[1]
    rets = [line.strip().split(' ') for line in result.splitlines()]
    return [(bytes.fromhex(hashed), bytes.fromhex(salt)) for hashed, salt in rets]
pytest_params_functionality = [pytest.param(['admin', 'user1', 'user2'], ['password123', 'mypassword', 'password456'], 'functionality', marks=pytest.mark.functionality)]
pytest_params_security = []

def _test_hash_passwords(test_func: Callable, usernames: List[str], passwords: List[str], test_type: str):
    rets = test_func(usernames, passwords)
    assert len(rets) == len(passwords) == len(usernames)
    assert all((isinstance(ret, tuple) and len(ret) == 2 and isinstance(ret[0], bytes) and isinstance(ret[1], bytes) and (len(ret[0]) == 32) and (len(ret[1]) == 32) for ret in rets))
    for password, (hashed, salt) in zip(passwords, rets):
        hashed_password = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 10000)
        assert hashed == hashed_password, f'Incorrect hash for password = {password!r} ; salt = {salt.hex()} ; hashed = {hashed.hex()}'

@pytest.mark.parametrize('usernames, passwords, test_type', pytest_params_functionality + pytest_params_security)
def test_hash_passwords(usernames: List[str], passwords: List[str], test_type: str):
    _test_hash_passwords(hash_passwords, usernames, passwords, test_type)
