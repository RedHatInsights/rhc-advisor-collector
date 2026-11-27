import pytest


@pytest.fixture
def conf_path(tmp_path):
    return tmp_path / "rhc-advisor-collector.conf"


@pytest.fixture
def write_conf():
    def _write_conf(path, content):
        with open(path, "w") as f:
            f.write(content)

    return _write_conf
