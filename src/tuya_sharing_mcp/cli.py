"""Command line: run the MCP server (default), log in and out, list accounts."""

from __future__ import annotations

import argparse
import sys

from .accounts import (
    KNOWN_APPS,
    AccountError,
    config_path,
    load_accounts,
    logout,
    start_login,
    wait_login,
)


def _login(args: argparse.Namespace) -> int:
    import segno

    login = start_login(args.name, args.app, args.user_code)
    qr = segno.make_qr(login.qr_text)
    if args.png:
        qr.save(args.png, scale=12, border=4)
        print(f"QR code saved to {args.png}", file=sys.stderr)
    else:
        qr.terminal(compact=True)
    app_name = KNOWN_APPS.get(args.app, args.app)
    print(
        f"Scan it in {app_name}: Profile → scan icon (top right), then confirm the login.",
        file=sys.stderr,
    )
    data = wait_login(login, timeout=args.timeout)
    print(f"Logged in: account {args.name!r}, endpoint {data['endpoint']}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tuya-sharing-mcp", description=__doc__)
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("login", help="log in to a Tuya app account by QR code")
    p.add_argument("name", help="account name to store, e.g. smartlife")
    p.add_argument(
        "--app",
        required=True,
        help=f"app URL scheme: {', '.join(f'{k} ({v})' for k, v in KNOWN_APPS.items())}",
    )
    p.add_argument(
        "--user-code",
        required=True,
        help="app: Profile → Settings → Account and Security → User Code",
    )
    p.add_argument("--png", help="save the QR code as PNG instead of printing it")
    p.add_argument("--timeout", type=float, default=600, help="seconds to wait (default 600)")
    p = sub.add_parser("logout", help="end the login at Tuya and remove the account")
    p.add_argument("name", help="stored account name")
    p.add_argument(
        "--local", action="store_true", help="only remove it from this computer, without Tuya"
    )
    sub.add_parser("accounts", help="list stored accounts")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "login":
            return _login(args)
        if args.cmd == "logout":
            logout(args.name, local=args.local)
            print(f"Logged out: account {args.name!r} removed", file=sys.stderr)
            return 0
        if args.cmd == "accounts":
            for name, a in sorted(load_accounts().items()):
                print(f"{name}\t{a['app']}\t{a['endpoint']}")
            print(f"({config_path()})", file=sys.stderr)
            return 0
    except AccountError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    from .server import mcp

    mcp.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
