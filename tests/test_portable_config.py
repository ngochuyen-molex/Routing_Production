from pathlib import Path
import os
import subprocess
import sys

from routing.core import config


def test_source_root_unchanged(monkeypatch):
    monkeypatch.delattr(config.sys, "frozen", raising=False)
    assert config.application_root() == Path(config.__file__).resolve().parents[3]


def test_frozen_settings_beside_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(config.sys, "frozen", True, raising=False)
    monkeypatch.setattr(config.sys, "executable", str(tmp_path / "routing.exe"))
    monkeypatch.chdir(tmp_path.parent)
    assert config.application_root() == tmp_path


def test_frozen_loads_local_settings_and_respects_environment(tmp_path):
    (tmp_path / ".env").write_text("ROUTING_PLANT=9999\nSNOWFLAKE_CONNECTION=pilot\n")
    environment = os.environ.copy()
    environment["ROUTING_PLANT"] = "1901"
    environment.pop("SNOWFLAKE_CONNECTION", None)
    script = (
        "import runpy, sys; sys.frozen=True; sys.executable=sys.argv[1]; "
        "settings=runpy.run_path(sys.argv[2]); "
        "assert settings['PLANT']=='1901'; "
        "assert settings['SNOWFLAKE_CONNECTION']=='pilot'"
    )
    subprocess.run([sys.executable, "-c", script, str(tmp_path / "routing.exe"),
                    str(Path(config.__file__).resolve())], env=environment,
                   cwd=tmp_path.parent, check=True)
