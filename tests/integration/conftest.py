import shutil

import pytest
from pykeepass import PyKeePass

from kpx_mcp.config import load_config
from kpx_mcp.log import configure
from kpx_mcp.storage.vault import init_vault


def use_vault(monkeypatch, directory):
    monkeypatch.setenv("KPX_DB", str(directory / "v" / "test.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", str(directory / "k" / "test.key"))
    monkeypatch.setenv("KPX_STATE_DIR", str(directory / "state"))
    for name in ("KPX_PASSWORD", "KPX_BACKUP_DIR", "KPX_LOG", "KPX_LOG_LEVEL", "KPX_LOG_RETENTION_DAYS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def cheap_vault(tmp_path_factory):
    directory = tmp_path_factory.mktemp("template")
    with pytest.MonkeyPatch.context() as monkeypatch:
        use_vault(monkeypatch, directory)
        init_vault()
        c = load_config()
    kp = PyKeePass(str(c.db), keyfile=str(c.keyfile))
    parameters = kp.kdbx.header.value.dynamic_header.kdf_parameters.data.dict
    parameters.M.value, parameters.I.value = 1024 * 1024, 1
    kp.save()
    c.db.chmod(0o600)
    return directory


@pytest.fixture(autouse=True)
def vault_env(tmp_path, monkeypatch, cheap_vault):
    use_vault(monkeypatch, tmp_path)
    for name in ("v", "k"):
        shutil.copytree(cheap_vault / name, tmp_path / name)
    configure(load_config())
    return tmp_path
