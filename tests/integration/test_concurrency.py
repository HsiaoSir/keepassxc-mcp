import asyncio
import json
import subprocess
import sys

import pytest
from mcp import Client
from support import posix_only

from kpx_mcp.config import load_config
from kpx_mcp.editing.entries import add_entry
from kpx_mcp.errors import KpxError
from kpx_mcp.lookup.search import search
from kpx_mcp.mcp_server import create_server
from kpx_mcp.storage.lock import exclusive_lock

HOLD_LOCK = """
import time
from kpx_mcp.config import load_config
from kpx_mcp.storage.lock import exclusive_lock
with exclusive_lock(load_config().db, 5):
    print("ready", flush=True)
    time.sleep(120)
"""


def start_cli(title):
    return subprocess.Popen([sys.executable, "-m", "kpx_mcp.cli", "add", f"P/{title}"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)


def finish(processes):
    for process in processes:
        _, errors = process.communicate(timeout=120)
        assert process.returncode == 0, errors


def titles():
    return {entry["title"] for entry in search()["entries"]}


async def add_in_parallel(client, wanted):
    results = await asyncio.gather(*[client.call_tool("kp_add", {"path": f"P/{title}"}) for title in wanted])
    assert not [r.content[0].text for r in results if r.is_error]
    found = await client.call_tool("kp_search", {})
    assert {f"P/{title}" for title in wanted} <= {e["path"] for e in found.structured_content["entries"]}


@pytest.mark.anyio
@pytest.mark.parametrize("cache_seconds", ["0", "60"])
async def test_parallel_tool_calls_are_all_saved(vault_env, monkeypatch, cache_seconds):
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", cache_seconds)
    monkeypatch.setenv("KPX_MCP_WRITE", "1")
    async with Client(create_server(load_config())) as client:
        for turn in range(5):
            await add_in_parallel(client, [f"{turn}-{number}" for number in range(4)])
    assert titles() == {f"{turn}-{number}" for turn in range(5) for number in range(4)}


@pytest.mark.anyio
@pytest.mark.parametrize("cache_seconds", ["0", "60"])
async def test_cli_processes_and_tool_calls_are_all_saved(vault_env, monkeypatch, cache_seconds):
    monkeypatch.setenv("KPX_MCP_CACHE_SECONDS", cache_seconds)
    monkeypatch.setenv("KPX_MCP_WRITE", "1")
    processes = [start_cli(f"cli-{number}") for number in range(3)]
    async with Client(create_server(load_config())) as client:
        for turn in range(4):
            await add_in_parallel(client, [f"mcp-{turn}-{number}" for number in range(2)])
    finish(processes)
    assert titles() == {f"cli-{number}" for number in range(3)} | {
        f"mcp-{turn}-{number}" for turn in range(4) for number in range(2)}


def test_waiting_is_limited_and_saves_nothing(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_LOCK_TIMEOUT", "1")
    database = load_config().db
    before = database.read_bytes()
    with exclusive_lock(database, 5), pytest.raises(KpxError, match="busy.*nothing was saved"):
        add_entry("A/x", password="p" * 10)
    assert database.read_bytes() == before and not (database.parent / "backups").exists()
    assert search()["count"] == 0


@posix_only
def test_every_path_to_a_database_shares_one_lock(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_LOCK_TIMEOUT", "1")
    database = load_config().db
    link, directory = vault_env / "link.kdbx", vault_env / "directory"
    link.symlink_to(database)
    directory.symlink_to(database.parent, target_is_directory=True)
    monkeypatch.chdir(database.parent)
    for alias in (str(link), str(directory / database.name), database.name):
        monkeypatch.setenv("KPX_DB", alias)
        with exclusive_lock(database, 5), pytest.raises(KpxError, match="busy"):
            add_entry("A/x", password="p" * 10)


def test_lock_of_a_killed_process_is_released(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_LOCK_TIMEOUT", "1")
    holder = subprocess.Popen([sys.executable, "-c", HOLD_LOCK], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "ready"
        with pytest.raises(KpxError, match="busy"):
            add_entry("A/x", password="p" * 10)
    finally:
        holder.kill()
        holder.communicate()
    add_entry("A/x", password="p" * 10)
    assert titles() == {"x"}


def test_only_one_process_creates_the_database(vault_env, monkeypatch):
    monkeypatch.setenv("KPX_DB", str(vault_env / "new" / "own.kdbx"))
    monkeypatch.setenv("KPX_KEYFILE", str(vault_env / "new" / "own.key"))
    processes = [subprocess.Popen([sys.executable, "-m", "kpx_mcp.cli", "init"], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) for _ in range(3)]
    outputs = [process.communicate(timeout=120) for process in processes]
    assert [process.returncode for process in processes] == [0, 0, 0], outputs
    created = [json.loads(output)["created"] for output, _ in outputs]
    assert sorted(len(files) for files in created) == [0, 0, 2]
    assert search()["count"] == 0


@pytest.fixture
def anyio_backend():
    return "asyncio"
