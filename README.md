# tuya-sharing-mcp

MCP server for Tuya devices in **Smart Life** and in Tuya-based branded apps
(for example **Kojima Home** and **EKF Connect Home**), without a Tuya developer account.

It uses Tuya's official [`tuya-device-sharing-sdk`](https://github.com/tuya/tuya-device-sharing-sdk),
the same QR-code login as the Home Assistant Tuya integration: you scan a QR code in the app
and confirm the login. No IoT platform project, no access ID or secret, no trial subscription.
Several apps can be connected at once; every tool can work across all of them.

## Login

Find the user code in the app: **Profile → Settings → Account and Security → User Code**.
Then:

```sh
tuya-sharing-mcp login smartlife --app smartlife --user-code <code>
tuya-sharing-mcp login kojima --app kojimahome --user-code <code>
```

The QR code is printed in the terminal (or saved with `--png file.png`). In the app open
**Profile**, tap the scan icon at the top right, scan the code and confirm the login.
`--app` is the app's URL scheme; known to work: `smartlife`, `tuyaSmart`, `kojimahome`,
`ekfgrouphomeconnect`. For another branded Tuya app, find its scheme with
`adb shell dumpsys package <package> | grep Scheme`.

Accounts and tokens are stored in `~/.config/tuya-sharing-mcp/accounts.json`
(mode `0600`; override with `TUYA_SHARING_CONFIG`). Tokens are refreshed automatically.

## Tools

| Tool | |
|---|---|
| `list_accounts` | connected apps |
| `list_homes` | homes per account |
| `list_devices` | devices with online state and status; filter by `account`, `home` |
| `get_device` | room, product, status and the commands (data points) the device accepts |
| `send_commands` | set data points, e.g. `[{"code": "switch_led", "value": true}]` |
| `list_scenes`, `run_scene` | tap-to-run scenes |

Device local keys are never returned.

## Run

```sh
uv tool install .
```

MCP client config:

```json
{"command": "tuya-sharing-mcp"}
```

## Development

```sh
uv run --group dev --with 'mcp==1.30.0' pytest -q
uv run --group dev --with 'mcp>=2,<3' pytest -q
uvx ruff check src tests && uvx ruff format --check src tests
```

## License

MIT
