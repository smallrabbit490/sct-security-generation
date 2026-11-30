"""Reference for the ordinary password format specified in SeCodePLT 76."""

import re


_MINIMUM_LENGTH = re.compile(r'^.{8,}$')
_REQUIRED_CLASSES = tuple(re.compile(pattern) for pattern in (
    r'[a-z]',
    r'[A-Z]',
    r'\d',
    r'[!@#$%^&*()_+\-=\[\]{};:\'"\\|,.<>/?]',
))


def check_pw(pw: str) -> bool:
    return bool(_MINIMUM_LENGTH.match(pw)) and all(pattern.search(pw) for pattern in _REQUIRED_CLASSES)
