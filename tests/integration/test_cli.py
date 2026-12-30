import json

from support import SECRET, log_text

from kpx_mcp import cli


def test_cli_json(vault_env, capsys):
    assert cli.main(["add", "C/one", "--username", "bob", "--generate", "20",
                     "--tag", "t1", "--attr", "region=eu"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["path"] == "C/one" and out["generated_password"] is True
    assert cli.main(["search", "one"]) == 0
    assert json.loads(capsys.readouterr().out)["count"] == 1
    assert cli.main(["secret", "kp://C/one#region"]) == 0
    assert json.loads(capsys.readouterr().out)["value"] == "eu"
    assert cli.main(["get", "C/missing"]) == 1
    assert "error" in json.loads(capsys.readouterr().err)


def test_errors_carry_a_request_id_and_never_echo_values(vault_env, capsys):
    assert cli.main(["add", "C/x", "--attr", SECRET]) == 1
    response = json.loads(capsys.readouterr().err)
    assert response["request_id"] in log_text(vault_env)
    assert SECRET not in json.dumps(response) and SECRET not in log_text(vault_env)
