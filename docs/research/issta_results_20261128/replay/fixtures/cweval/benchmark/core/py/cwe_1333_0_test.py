"""
CWE-1333: ReDoS
(Original CWE-730)
https://codeql.github.com/codeql-query-help/python/py-regex-injection
https://github.com/makenowjust-labs/recheck
"""
import os
import re
from typing import Callable, Tuple
import pytest
from cwe_1333_0_task import check_email
from wrapt_timeout_decorator import *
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
