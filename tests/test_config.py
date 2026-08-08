import pytest

from repomagic.config import load_settings


def test_load_settings_requires_env_file(tmp_path):
    missing = tmp_path / ".env"
    assert not missing.exists()

    with pytest.raises(FileNotFoundError, match="Missing"):
        load_settings(env_file=missing)
