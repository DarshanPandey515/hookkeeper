from pathlib import Path

import pytest

from backend.configuration.create_local_environment import create_local_environment


def test_creates_private_separate_environment_values(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    create_local_environment(path)
    values = dict(line.split("=", 1) for line in path.read_text().splitlines())
    assert len(values) == 6
    assert values["POSTGRES_PASSWORD"] in values["DATABASE_URL"]
    assert len(values["SECRET_KEY"]) >= 48
    assert path.stat().st_mode & 0o777 == 0o600


def test_does_not_overwrite_existing_environment(tmp_path: Path) -> None:
    path = tmp_path / ".env"
    path.write_text("EXISTING=value\n")
    with pytest.raises(FileExistsError):
        create_local_environment(path)
    assert path.read_text() == "EXISTING=value\n"
