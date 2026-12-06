import re

from utils import random_code


def test_random_code_has_seven_url_safe_characters() -> None:
    code = random_code()

    assert len(code) == 7
    assert re.fullmatch(r"[A-Za-z0-9_-]{7}", code)


def test_random_code_is_different_each_time() -> None:
    codes = {random_code() for _ in range(100)}

    assert len(codes) == 100
