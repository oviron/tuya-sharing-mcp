import json
import os
import stat
import subprocess
import sys
import time
from importlib.metadata import version
from types import SimpleNamespace

import pytest
import requests
from tuya_sharing.customerapi import CustomerApi
from tuya_sharing.exceptions import ApiRequestException

from tuya_sharing_mcp import accounts, server


class FakeApi:
    def __init__(self, homes, devices, ok=True):
        self.homes, self.devices, self.ok, self.posts = homes, devices, ok, []

    def get(self, path, params=None):
        if path == "/v1.0/m/life/users/homes":
            return {"success": True, "result": self.homes}
        if path == "/v1.0/m/life/ha/home/devices":
            return {"success": True, "result": self.devices.get(params["homeId"], [])}
        if path == "/v1.0/m/scene/ha/home/scenes":
            return {"success": True, "result": [{"scene_id": "sc1", "name": "Night"}]}
        raise AssertionError(path)

    def post(self, path, params, body):
        self.posts.append((path, body))
        if not self.ok:
            return {"success": False, "code": 2008, "msg": "command or value not support"}
        return {"success": True, "result": True}


def _dev(id_, name, **kw):
    return {
        "id": id_,
        "name": name,
        "category": "dj",
        "product_name": "Bulb",
        "online": True,
        "sub": False,
        "status": [{"code": "switch_led", "value": False}],
        **kw,
    }


@pytest.fixture
def two_accounts(monkeypatch, tmp_path):
    cfg = tmp_path / "accounts.json"
    monkeypatch.setenv("TUYA_SHARING_CONFIG", str(cfg))
    for name, app in (("smartlife", "smartlife"), ("kojima", "kojimahome")):
        accounts.save_account(
            name,
            {
                "app": app,
                "user_code": "u",
                "terminal_id": "t",
                "endpoint": "https://e",
                "token": {},
            },
        )
    apis = {
        "smartlife": FakeApi([{"ownerId": 1, "name": "Home"}], {"1": [_dev("d1", "Plug")]}),
        "kojima": FakeApi([{"ownerId": 2, "name": "Granny"}], {"2": [_dev("d2", "Lamp")]}),
    }
    spec = SimpleNamespace(
        id="d2",
        name="Lamp",
        category="dj",
        online=True,
        sub=False,
        status={"switch_led": False},
        function={"switch_led": SimpleNamespace(type="Boolean", values="{}")},
        status_range={},
    )

    def manager(name):
        if name not in apis:
            raise accounts.AccountError(f"unknown account {name!r}")
        return SimpleNamespace(
            customer_api=apis[name],
            device_repository=SimpleNamespace(query_devices_by_ids=lambda ids: [spec]),
            home_repository=SimpleNamespace(query_room_by_device=lambda i: None),
        )

    sessions = accounts.Sessions(cfg)
    monkeypatch.setattr(sessions, "manager", manager)
    monkeypatch.setattr(server, "sessions", sessions)
    server._device_account.clear()
    return apis, cfg


def test_account_file_is_private(two_accounts):
    _, cfg = two_accounts
    assert stat.S_IMODE(os.stat(cfg).st_mode) == 0o600


async def test_list_accounts_hides_tokens(two_accounts):
    out = json.loads(await server.list_accounts())
    assert [a["account"] for a in out] == ["kojima", "smartlife"]
    assert all("token" not in a and "user_code" not in a for a in out)
    assert out[0]["app_name"] == "kojimahome"  # not a supported app: raw scheme


async def test_list_devices_spans_accounts_and_filters(two_accounts):
    every = json.loads(await server.list_devices())
    assert {(d["account"], d["home"], d["id"]) for d in every} == {
        ("kojima", "Granny", "d2"),
        ("smartlife", "Home", "d1"),
    }
    assert every[0]["status"] == {"switch_led": False}
    only = json.loads(await server.list_devices(account="kojima", home="Granny"))
    assert [d["id"] for d in only] == ["d2"]


async def test_unknown_account_is_an_error(two_accounts):
    with pytest.raises(server.TuyaError, match="unknown account"):
        await server.list_devices(account="nope")


async def test_send_commands_goes_to_the_owning_account(two_accounts):
    apis, _ = two_accounts
    out = json.loads(await server.send_commands("d2", [{"code": "switch_led", "value": True}]))
    assert out["account"] == "kojima"
    assert apis["kojima"].posts == [
        ("/v1.1/m/thing/d2/commands", {"commands": [{"code": "switch_led", "value": True}]})
    ]
    assert apis["smartlife"].posts == []


async def test_send_commands_rejects_unknown_code(two_accounts):
    apis, _ = two_accounts
    with pytest.raises(server.TuyaError, match="accepted codes"):
        await server.send_commands("d2", [{"code": "bright_value", "value": 10}])
    assert apis["kojima"].posts == []


async def test_send_commands_reports_api_refusal(two_accounts):
    apis, _ = two_accounts
    apis["kojima"].ok = False
    with pytest.raises(server.TuyaError, match="not support"):
        await server.send_commands("d2", [{"code": "switch_led", "value": True}])


async def test_unknown_device_is_an_error(two_accounts):
    with pytest.raises(server.TuyaError, match="not found"):
        await server.get_device("zzz")


async def test_list_scenes(two_accounts):
    out = json.loads(await server.list_scenes(account="smartlife"))
    assert out == [
        {
            "account": "smartlife",
            "home": "Home",
            "home_id": "1",
            "scene_id": "sc1",
            "name": "Night",
            "enabled": None,
        }
    ]


async def _error_text(tool, args):
    """What the client gets when a tool fails."""
    try:
        result = await server.mcp.call_tool(tool, args)
    except server.ToolError as exc:  # mcp 1.x raises
        return str(exc)
    assert result.is_error  # mcp 2.x returns an error result
    return result.content[0].text


async def test_error_text_reaches_the_client(two_accounts):
    assert "unknown account" in await _error_text("list_devices", {"account": "nope"})


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (
            ApiRequestException(error_code=1010, error_message="token invalid"),
            "Tuya refused: 1010 token invalid",
        ),
        (
            requests.ConnectionError("Max retries exceeded with url: /v1.0/m/token/SECRET"),
            "request to Tuya failed: ConnectionError",
        ),
        (requests.ReadTimeout("read timed out"), "request to Tuya failed: ReadTimeout"),
        (ValueError("SECRET"), "unexpected ValueError"),
    ],
)
async def test_cloud_failure_reaches_the_client(two_accounts, monkeypatch, answer, reason):
    def get(path, params=None):
        raise answer

    monkeypatch.setattr(two_accounts[0]["smartlife"], "get", get)
    text = await _error_text("list_homes", {"account": "smartlife"})
    assert reason in text and "SECRET" not in text


def test_token_refresh_is_saved(two_accounts):
    _, cfg = two_accounts
    tok = {"t": 1, "uid": "u", "expire_time": 7200, "access_token": "a2", "refresh_token": "r2"}
    accounts._SaveToken("kojima", cfg).update_token(tok)
    assert accounts.load_accounts(cfg)["kojima"]["token"] == tok


def test_server_reports_its_version():
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0"},
        },
    }
    with subprocess.Popen(
        [sys.executable, "-m", "tuya_sharing_mcp.cli"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:
        proc.stdin.write(json.dumps(init) + "\n")
        proc.stdin.flush()
        info = json.loads(proc.stdout.readline())["result"]["serverInfo"]
        proc.stdin.close()
    assert info["version"] == version("tuya-sharing-mcp")


def test_only_a_new_folder_is_made_private(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o755)
    for folder, mode in ((shared, 0o755), (tmp_path / "new", 0o700)):
        path = folder / "account.json"
        accounts.save_account("a", {}, path)
        assert stat.S_IMODE(folder.stat().st_mode) == mode
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.fixture
def tuya_api(monkeypatch, tmp_path):
    """One stored account and a fake Tuya answering the SDK's own requests."""
    cfg = tmp_path / "accounts.json"
    token = {
        "t": int(time.time() * 1000),
        "uid": "u",
        "expire_time": 7200,
        "access_token": "a",
        "refresh_token": "r",
    }
    for name in ("one", "two"):
        accounts.save_account(
            name,
            {"app": "smartlife", "user_code": "c", "terminal_id": f"t-{name}", "endpoint": "e"}
            | {"token": token},
            cfg,
        )
    api = SimpleNamespace(cfg=cfg, posts=[], answer={"success": True, "result": True})

    def post(self, path, params=None, body=None):
        api.posts.append((path, body))
        if isinstance(api.answer, Exception):
            raise api.answer
        return api.answer

    monkeypatch.setattr(CustomerApi, "post", post)
    return api


def test_logout_expires_the_login_and_forgets_the_account(tuya_api):
    accounts.logout("one", tuya_api.cfg)
    body = {"accessToken": "a", "terminalId": "t-one"}
    assert tuya_api.posts == [("/v1.0/m/token/terminal/expire", body)]
    assert list(accounts.load_accounts(tuya_api.cfg)) == ["two"]


@pytest.mark.parametrize(
    "answer", [None, ApiRequestException(error_code=1010, error_message="token invalid")]
)
def test_failed_logout_keeps_the_account_unless_local(tuya_api, answer):
    tuya_api.answer = answer
    with pytest.raises(accounts.AccountError, match="did not end the login"):
        accounts.logout("one", tuya_api.cfg)
    assert "one" in accounts.load_accounts(tuya_api.cfg)
    tuya_api.posts.clear()
    accounts.logout("one", tuya_api.cfg, local=True)
    assert tuya_api.posts == [] and list(accounts.load_accounts(tuya_api.cfg)) == ["two"]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("list_homes", {}),
        ("get_device", {"device_id": "d1"}),
        ("send_commands", {"device_id": "d1", "commands": [{"code": "x", "value": 1}]}),
        ("run_scene", {"account": "one", "home_id": "1", "scene_id": "s"}),
    ],
)
async def test_http_error_reaches_the_client(tuya_api, monkeypatch, tool, args):
    tuya_api.answer = None  # what the SDK returns for one
    monkeypatch.setattr(CustomerApi, "get", lambda self, path, params=None: None)
    monkeypatch.setattr(server, "sessions", accounts.Sessions(tuya_api.cfg))
    monkeypatch.setattr(server, "_device_account", {"d1": "one"})
    assert "Tuya answered with an HTTP error" in await _error_text(tool, args)
