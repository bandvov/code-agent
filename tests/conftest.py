import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    from code_agent import safety

    safety.set_workspace(tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path
