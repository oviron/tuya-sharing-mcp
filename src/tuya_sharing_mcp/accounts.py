"""Account store and Tuya sharing sessions.

Each account is one login into one Tuya app (Smart Life or Tuya Smart). Tokens live in
a JSON file readable only by the user; the SDK refreshes them and the new token is
written back.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from requests import RequestException
from tuya_sharing import LoginControl, Manager, SharingTokenListener
from tuya_sharing.customerapi import CustomerApi
from tuya_sharing.exceptions import TuyaSDKException

# Client ID of the official Home Assistant Tuya integration. The QR login of
# tuya-device-sharing-sdk is issued to it.
CLIENT_ID = "HA_3y9q4ak7g4ephrvke"

# App URL schemes whose apps confirm the QR login. Branded Tuya apps (for example
# Kojima Home) get a QR code from the API too, but their scanner answers "Please use
# the designated APP to scan the code to log in" and the login never completes.
KNOWN_APPS = {
    "smartlife": "Smart Life",
    "tuyaSmart": "Tuya Smart",
}

_TOKEN_KEYS = ("t", "uid", "expire_time", "access_token", "refresh_token")


class AccountError(RuntimeError):
    """Configuration or login problem with an account."""


class HttpError(TuyaSDKException):
    """Tuya answered with an HTTP error."""


def _raise_http_errors(api: CustomerApi) -> None:
    """The SDK logs an HTTP error and returns None, which its own callers then trip over."""

    def checked(request: Callable[..., Any]) -> Callable[..., Any]:
        def call(*args: Any, **kwargs: Any) -> Any:
            response = request(*args, **kwargs)
            if response is None:
                raise HttpError("Tuya answered with an HTTP error")
            return response

        return call

    api.get, api.post = checked(api.get), checked(api.post)


def config_path() -> Path:
    env = os.environ.get("TUYA_SHARING_CONFIG")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".config" / "tuya-sharing-mcp" / "accounts.json"


_lock = threading.Lock()


def load_accounts(path: Path | None = None) -> dict[str, dict[str, Any]]:
    path = path or config_path()
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def save_account(name: str, data: dict[str, Any] | None, path: Path | None = None) -> None:
    """Write one account atomically, or remove it if `data` is None. The file stays private."""
    path = path or config_path()
    with _lock:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        accounts = load_accounts(path)
        if data is None:
            accounts.pop(name, None)
        else:
            accounts[name] = data
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
        tmp.replace(path)


@dataclass
class QrLogin:
    """A pending QR login: show `qr_text` as a QR code and scan it in the app."""

    name: str
    app: str
    user_code: str
    token: str

    @property
    def qr_text(self) -> str:
        return f"tuyaSmart--qrLogin?token={self.token}"


def start_login(name: str, app: str, user_code: str) -> QrLogin:
    result = LoginControl().qr_code(CLIENT_ID, app, user_code)
    if not result.get("success"):
        raise AccountError(
            f"QR login refused for app {app!r}: {result.get('code')} {result.get('msg')}"
        )
    return QrLogin(name, app, user_code, result["result"]["qrcode"])


def wait_login(
    login: QrLogin, timeout: float = 600, interval: float = 3, path: Path | None = None
) -> dict[str, Any]:
    """Poll until the QR code is confirmed in the app, then store the account."""
    control = LoginControl()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ok, info = control.login_result(login.token, CLIENT_ID, login.user_code)
        if ok:
            data = {
                "app": login.app,
                "user_code": login.user_code,
                "terminal_id": info["terminal_id"],
                "endpoint": info["endpoint"],
                "username": info.get("username", ""),
                "token": {k: info[k] for k in _TOKEN_KEYS},
            }
            save_account(login.name, data, path)
            return data
        time.sleep(interval)
    raise AccountError("QR login was not confirmed in time; start it again")


class _SaveToken(SharingTokenListener):
    def __init__(self, name: str, path: Path | None) -> None:
        self.name = name
        self.path = path

    def update_token(self, token_info: dict[str, Any]) -> None:
        data = load_accounts(self.path).get(self.name)
        if data is not None:
            data["token"] = {k: token_info[k] for k in _TOKEN_KEYS}
            save_account(self.name, data, self.path)


def logout(name: str, path: Path | None = None, local: bool = False) -> None:
    """Expire the login at Tuya, then forget the account; `local` skips Tuya."""
    if name not in load_accounts(path):
        raise AccountError(f"unknown account {name!r}; known: {sorted(load_accounts(path))}")
    if not local:
        manager = Sessions(path).manager(name)
        post, answers = manager.customer_api.post, []

        def recorded(*args: Any) -> Any:
            answers.append(post(*args))
            return answers[-1]

        manager.customer_api.post = recorded  # unload() drops the answer, which may be a failure
        try:
            manager.unload()
        except (TuyaSDKException, RequestException) as exc:
            answers, reason = [], str(exc)
        else:
            reason = "no confirmation from Tuya"
        if not (answers and answers[-1] and answers[-1].get("success")):
            raise AccountError(
                f"Tuya did not end the login: {reason}. The account is kept; "
                "`logout --local` removes it from this computer only"
            )
    save_account(name, None, path)


class Sessions:
    """One SDK Manager per account, created on first use."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._managers: dict[str, Manager] = {}
        self._lock = threading.Lock()

    def names(self) -> list[str]:
        return sorted(load_accounts(self.path))

    def info(self) -> dict[str, dict[str, Any]]:
        return load_accounts(self.path)

    def manager(self, name: str) -> Manager:
        with self._lock:
            if name not in self._managers:
                accounts = load_accounts(self.path)
                if name not in accounts:
                    raise AccountError(
                        f"unknown account {name!r}; known: {sorted(accounts)}. "
                        "Add one with `tuya-sharing-mcp login`."
                    )
                a = accounts[name]
                self._managers[name] = Manager(
                    CLIENT_ID,
                    a["user_code"],
                    a["terminal_id"],
                    a["endpoint"],
                    a["token"],
                    _SaveToken(name, self.path),
                )
                _raise_http_errors(self._managers[name].customer_api)
            return self._managers[name]
