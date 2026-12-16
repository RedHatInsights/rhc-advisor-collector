import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

# collector/com.redhat.advisor isn't a .py file and can't be imported by
# name, so load it explicitly and register it as "rhc" for test modules to
# import normally.
_COLLECTOR_PATH = Path(__file__).resolve().parent.parent / "collector" / "com.redhat.advisor"
_loader = importlib.machinery.SourceFileLoader("rhc", str(_COLLECTOR_PATH))
_spec = importlib.util.spec_from_loader("rhc", _loader)
_rhc = importlib.util.module_from_spec(_spec)
sys.modules["rhc"] = _rhc
_loader.exec_module(_rhc)


@pytest.fixture
def conf_path(tmp_path):
    return tmp_path / "rhc-advisor-collector.conf"


@pytest.fixture
def write_conf():
    def _write_conf(path, content):
        with open(path, "w") as f:
            f.write(content)

    return _write_conf
