"""MCP tools over the Tuya sharing API (Smart Life and Tuya-based OEM apps)."""

from __future__ import annotations

import asyncio
import functools
import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from importlib.metadata import version
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field
from requests import RequestException
from tuya_sharing.exceptions import ApiRequestException

try:  # mcp >= 2: FastMCP was renamed to MCPServer
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP
    from mcp.server.fastmcp.exceptions import ToolError

    def MCPServer(name: str, version: str) -> FastMCP:  # noqa: N802
        server = FastMCP(name)
        server._mcp_server.version = version  # FastMCP has no argument for it
        return server


from .accounts import KNOWN_APPS, AccountError, Sessions


class TuyaError(ToolError):
    """An error whose message the client should see."""


READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
CONTROL = ToolAnnotations(destructiveHint=True, idempotentHint=False, openWorldHint=True)

mcp = MCPServer("tuya-sharing", version=version("tuya-sharing-mcp"))
sessions = Sessions()


def _tool(annotations: ToolAnnotations) -> Callable[[Callable], Callable]:
    """Register a tool whose errors reach the client: the SDK hides all but ToolError."""

    def decorator(fn: Callable[..., Awaitable[str]]) -> Callable[..., Awaitable[str]]:
        @functools.wraps(fn)
        async def run(*args: Any, **kwargs: Any) -> str:
            try:
                return await fn(*args, **kwargs)
            except ToolError:
                raise
            except AccountError as exc:
                raise TuyaError(str(exc)) from exc
            except ApiRequestException as exc:
                raise TuyaError(f"Tuya refused: {exc.error_code} {exc.error_message}") from exc
            except RequestException as exc:
                # Not str(exc): it holds the request URL, and some URLs hold a token.
                raise TuyaError(f"request to Tuya failed: {type(exc).__name__}") from exc
            except Exception as exc:
                raise TuyaError(f"{type(exc).__name__}: {exc}") from exc

        return mcp.tool(annotations=annotations)(run)

    return decorator


# device id -> account name, filled by listings
_device_account: dict[str, str] = {}


def _iso(ts: Any) -> str | None:
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), UTC).isoformat()


def _status(raw: list[dict[str, Any]] | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    return {s["code"]: s.get("value") for s in raw if "code" in s}


def _check(response: dict[str, Any] | None, what: str) -> Any:
    if response is None:  # the SDK logs the HTTP status and drops it
        raise TuyaError(f"{what} failed: Tuya answered with an HTTP error")
    if not response.get("success"):
        raise TuyaError(f"{what} failed: {response.get('code')} {response.get('msg')}")
    return response.get("result")


def _accounts(account: str) -> list[str]:
    names = sessions.names()
    if not names:
        raise TuyaError("no accounts configured; add one with `tuya-sharing-mcp login`")
    if account == "":
        return names
    if account not in names:
        raise TuyaError(f"unknown account {account!r}; known: {names}")
    return [account]


def _homes(name: str) -> list[dict[str, str]]:
    api = sessions.manager(name).customer_api
    result = _check(api.get("/v1.0/m/life/users/homes"), f"{name}: list homes")
    return [{"id": str(h["ownerId"]), "name": h["name"]} for h in result]


def _list_devices_sync(account: str, home: str) -> list[dict[str, Any]]:
    out = []
    for name in _accounts(account):
        api = sessions.manager(name).customer_api
        for h in _homes(name):
            if home and home not in (h["id"], h["name"]):
                continue
            result = _check(
                api.get("/v1.0/m/life/ha/home/devices", {"homeId": h["id"]}),
                f"{name}: list devices of {h['name']}",
            )
            for d in result:
                _device_account[d["id"]] = name
                out.append(
                    {
                        "account": name,
                        "home": h["name"],
                        "id": d["id"],
                        "name": d.get("name"),
                        "category": d.get("category"),
                        "product": d.get("product_name"),
                        "online": d.get("online"),
                        "sub_device": d.get("sub"),
                        "status": _status(d.get("status", [])),
                    }
                )
    return out


def _find_account(device_id: str) -> str:
    if device_id not in _device_account:
        _list_devices_sync("", "")
    if device_id not in _device_account:
        raise TuyaError(f"device {device_id!r} not found in any account")
    return _device_account[device_id]


def _values(raw: Any) -> Any:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except ValueError:
            return raw
    return raw


def _get_device_sync(device_id: str) -> dict[str, Any]:
    name = _find_account(device_id)
    m = sessions.manager(name)
    devices = m.device_repository.query_devices_by_ids([device_id])
    if not devices:
        raise TuyaError(f"device {device_id!r} not returned by account {name!r}")
    d = devices[0]
    room = m.home_repository.query_room_by_device(device_id)
    return {
        "account": name,
        "id": d.id,
        "name": d.name,
        "room": room.name if room else None,
        "category": d.category,
        "product": getattr(d, "product_name", None),
        "product_id": getattr(d, "product_id", None),
        "model": getattr(d, "model", None),
        "online": d.online,
        "sub_device": d.sub,
        "node_id": getattr(d, "node_id", None),
        "local_control": bool(getattr(d, "support_local", False)),
        "has_local_key": bool(getattr(d, "local_key", "")),
        "paired_at": _iso(getattr(d, "create_time", None)),
        "activated_at": _iso(getattr(d, "active_time", None)),
        "updated_at": _iso(getattr(d, "update_time", None)),
        "status": dict(d.status),
        "functions": {
            code: {"type": f.type, "values": _values(f.values)} for code, f in d.function.items()
        },
        "status_range": {
            code: {"type": s.type, "values": _values(s.values)}
            for code, s in d.status_range.items()
        },
    }


def _send_commands_sync(device_id: str, commands: list[dict[str, Any]]) -> dict[str, Any]:
    if not commands:
        raise TuyaError("commands must not be empty")
    name = _find_account(device_id)
    m = sessions.manager(name)
    devices = m.device_repository.query_devices_by_ids([device_id])
    if not devices:
        raise TuyaError(f"device {device_id!r} not returned by account {name!r}")
    functions = devices[0].function
    for c in commands:
        if set(c) != {"code", "value"}:
            raise TuyaError(f"each command needs exactly 'code' and 'value': {c!r}")
        if c["code"] not in functions:
            raise TuyaError(
                f"device does not accept {c['code']!r}; accepted codes: {sorted(functions)}"
            )
    result = _check(
        m.customer_api.post(f"/v1.1/m/thing/{device_id}/commands", None, {"commands": commands}),
        f"send commands to {device_id}",
    )
    return {"account": name, "device_id": device_id, "sent": commands, "result": result}


def _list_scenes_sync(account: str) -> list[dict[str, Any]]:
    out = []
    for name in _accounts(account):
        api = sessions.manager(name).customer_api
        for h in _homes(name):
            result = _check(
                api.get("/v1.0/m/scene/ha/home/scenes", {"homeId": h["id"]}),
                f"{name}: list scenes of {h['name']}",
            )
            for s in result:
                out.append(
                    {
                        "account": name,
                        "home": h["name"],
                        "home_id": h["id"],
                        "scene_id": s.get("scene_id") or s.get("id"),
                        "name": s.get("name"),
                        "enabled": s.get("enabled"),
                    }
                )
    return out


@_tool(READ_ONLY)
async def list_accounts() -> str:
    """List connected Tuya app accounts (Smart Life, Tuya Smart)."""
    info = sessions.info()
    return json.dumps(
        [
            {
                "account": name,
                "app": a["app"],
                "app_name": KNOWN_APPS.get(a["app"], a["app"]),
                "endpoint": a["endpoint"],
            }
            for name, a in sorted(info.items())
        ],
        ensure_ascii=False,
    )


@_tool(READ_ONLY)
async def list_homes(
    account: Annotated[str, Field(description="Account name; empty: all accounts")] = "",
) -> str:
    """List homes of each account."""

    def run():
        return [{"account": n, **h} for n in _accounts(account) for h in _homes(n)]

    return json.dumps(await asyncio.to_thread(run), ensure_ascii=False)


@_tool(READ_ONLY)
async def list_devices(
    account: Annotated[str, Field(description="Account name; empty: all accounts")] = "",
    home: Annotated[str, Field(description="Home name or ID; empty: all homes")] = "",
) -> str:
    """List devices with online state and current status (data point codes and values)."""
    return json.dumps(
        await asyncio.to_thread(_list_devices_sync, account, home), ensure_ascii=False
    )


@_tool(READ_ONLY)
async def get_device(device_id: str) -> str:
    """Device details: room, product, online, status, and the commands it accepts."""
    return json.dumps(await asyncio.to_thread(_get_device_sync, device_id), ensure_ascii=False)


@_tool(CONTROL)
async def send_commands(
    device_id: str,
    commands: Annotated[
        list[dict[str, Any]],
        Field(
            description='Commands as [{"code": "switch_led", "value": true}]; '
            "codes and value ranges are in get_device().functions"
        ),
    ],
) -> str:
    """Send commands (data point values) to a device. Changes the device's real state."""
    return json.dumps(
        await asyncio.to_thread(_send_commands_sync, device_id, commands), ensure_ascii=False
    )


@_tool(READ_ONLY)
async def list_scenes(
    account: Annotated[str, Field(description="Account name; empty: all accounts")] = "",
) -> str:
    """List tap-to-run scenes of each home."""
    return json.dumps(await asyncio.to_thread(_list_scenes_sync, account), ensure_ascii=False)


@_tool(CONTROL)
async def run_scene(account: str, home_id: str, scene_id: str) -> str:
    """Run a tap-to-run scene. Changes the real state of its devices."""

    def run():
        _accounts(account)
        result = _check(
            sessions.manager(account).customer_api.post(
                "/v1.0/m/scene/ha/trigger", None, {"homeId": home_id, "sceneId": scene_id}
            ),
            f"run scene {scene_id}",
        )
        return {"account": account, "scene_id": scene_id, "result": result}

    return json.dumps(await asyncio.to_thread(run), ensure_ascii=False)
