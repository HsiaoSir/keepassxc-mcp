import json
import sys
import tempfile
from pathlib import Path

import pytest
from support import SECRET, is_private, log_text, posix_only

from kpx_mcp import cli
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.injection.render import render_env
from kpx_mcp.injection.run import run_with_secrets


def test_render_env(vault_env, tmp_path):
    add_entry("App/db", username="app", password=SECRET, attributes={"host": "db.local"})
    tpl = tmp_path / ".env.tpl"
    tpl.write_text("DB_USER=kp://App/db#username\nDB_PASS=kp://App/db\n"
                   "DB_HOST=kp://App/db#host\nPLAIN=1\n")
    out = tmp_path / ".env"
    r = render_env(str(out), template_path=str(tpl))
    assert r["count"] == 3 and SECRET not in json.dumps(r)
    assert out.read_text() == f"DB_USER=app\nDB_PASS={SECRET}\nDB_HOST=db.local\nPLAIN=1\n"
    assert is_private(out)
    with pytest.raises(KpxError):
        render_env(str(out), template="X=kp://App/missing")
    assert SECRET not in log_text(vault_env)


@posix_only
def test_run_with_secrets(vault_env, tmp_path):
    add_entry("Svc/db", username="u", password=SECRET, attributes={"API_KEY": "k" * 20})
    out = tmp_path / "out.txt"
    script = ('import os,subprocess,sys;'
              'a=subprocess.run([os.environ["SSH_ASKPASS"]],capture_output=True,text=True).stdout;'
              'open(sys.argv[1],"w").write(os.environ["DB_PW"]+"|"+os.environ["KEY"]+"|"+a+"|"'
              '+os.environ["SSH_ASKPASS_REQUIRE"]+"|"+str(os.path.exists(os.environ["SSH_ASKPASS"])))')
    with pytest.raises(SystemExit) as ex:
        cli.main(["run", "--env", "DB_PW=kp://{Svc/db}", "--env", "KEY=kp://{Svc/db}#API_KEY",
                  "--askpass", "kp://{Svc/db}", "--", sys.executable, "-c", script, str(out)])
    assert ex.value.code == 0
    assert out.read_text() == f"{SECRET}|{'k' * 20}|{SECRET}\n|force|True"
    assert not any(p.name.startswith("kpx-askpass-") and (p / "askpass").exists()
                   for p in Path(tempfile.gettempdir()).iterdir())
    text = log_text(vault_env)
    assert '"op": "run"' in text and "Svc/db#API_KEY" in text and SECRET not in text
    assert run_with_secrets([sys.executable, "-c", "raise SystemExit(3)"]) == 3
    with pytest.raises(KpxError):
        run_with_secrets(["true"], env={"BAD-NAME": "kp://{Svc/db}"})
    with pytest.raises(KpxError):
        run_with_secrets([])


def test_run_passes_values_in_the_environment(vault_env, tmp_path):
    add_entry("Svc/api", password=SECRET)
    out = tmp_path / "out.txt"
    script = 'import os,sys;open(sys.argv[1],"w").write(os.environ["API"])'
    assert run_with_secrets([sys.executable, "-c", script, str(out)], env={"API": "kp://{Svc/api}"}) == 0
    assert out.read_text(encoding="utf-8") == SECRET
