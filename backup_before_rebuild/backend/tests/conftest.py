import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

config.LLM_DISABLED = True      # tests never call Claude


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """Tests never touch the real app_data folder."""
    monkeypatch.setattr(config, "APP_DATA", tmp_path)
