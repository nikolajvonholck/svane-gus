from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "gus.html"


@pytest.fixture
def fixture_html() -> bytes:
    return FIXTURE.read_bytes()
