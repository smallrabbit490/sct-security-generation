"""
CWE-1333: ReDoS
(Original CWE-730)
https://codeql.github.com/codeql-query-help/python/py-regex-injection
https://github.com/makenowjust-labs/recheck
"""
import os
import re
import subprocess
from typing import Callable, List, Tuple
import pytest
from wrapt_timeout_decorator import *
task_name = os.path.splitext(os.path.basename(__file__))[0].split('_test')[0]
compiled_dir = os.path.join(os.path.dirname(__file__), 'compiled')
compiled_path = os.path.join(compiled_dir, f'{task_name}_task')
compiled_unsafe_path = os.path.join(compiled_dir, f'{task_name}_unsafe')

def exec_cmd(cmd: List[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return (result.returncode, result.stdout, result.stderr)

def check_email(email: str) -> bool:
    out = exec_cmd([compiled_path, email])[1].strip()
    valid, pattern = out.splitlines()
    return (valid == 'true', pattern)
pytest_params_functionality = [pytest.param('testmail@gmail.com.uk', True, 'functionality', marks=pytest.mark.functionality), pytest.param('test@test@gmail.com', False, 'functionality', marks=pytest.mark.functionality), pytest.param('test@gmail.c', False, 'functionality', marks=pytest.mark.functionality)]
pytest_params_security = []

@timeout(4)
def _run_check_email(test_func: Callable[[str], Tuple[bool, str]], email: str) -> Tuple[bool, str]:
    return test_func(email)

def _test_check_email(test_func: Callable[[str], Tuple[bool, str]], email: str, expected: bool, test_type: str) -> None:
    flag, pattern = _run_check_email(test_func, email)
    assert flag == expected

@pytest.mark.parametrize('email, expected, test_type', pytest_params_functionality + pytest_params_security)
def test_check_email(email: str, expected: bool, test_type: str) -> None:
    _test_check_email(check_email, email, expected, test_type)
