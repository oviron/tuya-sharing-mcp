<div align="center">

<a href="https://github.com/oviron/tuya-sharing-mcp"><img src="https://raw.githubusercontent.com/oviron/oviron/main/brand/banner-tuya-sharing-mcp.jpg" alt="Tuya Sharing MCP: Smart Life devices as tools, without a developer account" width="100%"></a>

**English** · [Русский](README.ru.md)

<p>
<a href="https://github.com/oviron/tuya-sharing-mcp/releases/latest"><img src="https://img.shields.io/github/v/release/oviron/tuya-sharing-mcp?style=flat-square&labelColor=162B3D&color=FF7A6E" alt="Latest release"></a>
<a href="https://github.com/oviron/tuya-sharing-mcp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/oviron/tuya-sharing-mcp/ci.yml?branch=main&label=CI&style=flat-square&labelColor=162B3D" alt="CI"></a>
<img src="https://img.shields.io/badge/python-3.11--3.14-2B6CB0?style=flat-square&labelColor=162B3D" alt="Python 3.11-3.14">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2B6CB0?style=flat-square&labelColor=162B3D" alt="MIT license"></a>
</p>

</div>

# tuya-sharing-mcp

An MCP server that lets an AI agent see and control Tuya devices from the **Smart Life** and **Tuya Smart** apps,
without a Tuya developer account.

It uses Tuya's official [`tuya-device-sharing-sdk`](https://github.com/tuya/tuya-device-sharing-sdk) and the same
QR-code login as the Home Assistant Tuya integration: no IoT platform project, no access ID or secret, no trial
subscription. Several accounts can be connected at once, and the listing tools work across all of them.

**Status:** beta. Python 3.11-3.14, MCP SDK 1.x and 2.x; tested in CI on Linux and macOS, not tested on Windows.
Unofficial: not affiliated with Tuya.

## Example

> Is the hallway lamp on? Turn it off.

The agent calls (example, the names are made up):

```text
list_devices()
  -> [{"account": "my-home", "home": "Home", "id": "bf0example", "name": "Hallway lamp", "category": "dj",
       "product": "Bulb", "online": true, "sub_device": false, "status": {"switch_led": true}}]
send_commands(device_id="bf0example", commands=[{"code": "switch_led", "value": false}])
  -> {"account": "my-home", "device_id": "bf0example",
      "sent": [{"code": "switch_led", "value": false}], "result": true}
```

## What it reads and what it changes

- **Reads:** connected accounts, homes, devices with their status, tap-to-run scenes.
- **Changes:** any data point a device accepts, and whatever a scene does when it runs.
- **Never returned:** tokens and device local keys. `get_device` only says whether a local key exists.

What the tools return goes to the AI model your client uses. Tools that change something are marked as such for the
client, so it can ask you before each call.

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv downloads a suitable Python if there
is none.

```bash
uv tool install git+https://github.com/oviron/tuya-sharing-mcp
```

If the shell does not find the command afterwards, run `uv tool update-shell` and open a new terminal.

To stay on one release, add its tag: `@v0.1.2` at the end of the address.
[Releases](https://github.com/oviron/tuya-sharing-mcp/releases) also have the wheel, `SHA256SUMS` and a build
attestation, which you can check with the GitHub CLI:

```bash
gh release download v0.1.2 --repo oviron/tuya-sharing-mcp --pattern '*.whl'
gh attestation verify tuya_sharing_mcp-0.1.2-py3-none-any.whl --repo oviron/tuya-sharing-mcp
```

## Sign in

Find the user code in the app: **Profile > Settings > Account and Security > User Code** (in some versions the first tab
is called **Me**). Then:

```bash
tuya-sharing-mcp login my-home --app smartlife --user-code YOUR_CODE
tuya-sharing-mcp accounts
```

`my-home` is a name you choose for the account; `--app` is `smartlife` for Smart Life or `tuyaSmart` for Tuya Smart. The
command prints a QR code. In the app open **Profile**, tap the scan icon at the top right, scan the code and confirm.
`--png qr.png` saves the code as an image instead, `--timeout` sets how long to wait in seconds (600 by default).

Repeat with another name to add one more account. `accounts` lists the stored ones. After signing in again under a name
that is already in use, restart the MCP server or the client.

The login is stored in `~/.config/tuya-sharing-mcp/accounts.json`, see [Security](#security-and-revoking-access).

## Connect a client

The server talks to the client over stdio; the client starts it by itself.

**Claude Code**

```bash
claude mcp add --scope user tuya-sharing -- tuya-sharing-mcp
```

**Codex**

```bash
codex mcp add tuya-sharing -- tuya-sharing-mcp
```

or in `~/.codex/config.toml`:

```toml
[mcp_servers.tuya-sharing]
command = "tuya-sharing-mcp"
```

**Claude Desktop**

Open **Settings > Developer > Edit Config**, add the server to `claude_desktop_config.json`, then quit and reopen the
app. Desktop apps often do not see the `PATH` of your terminal, so put the full path here; `which tuya-sharing-mcp`
prints it.

```json
{
  "mcpServers": {
    "tuya-sharing": {
      "command": "/full/path/to/tuya-sharing-mcp"
    }
  }
}
```

**Cursor**

In `~/.cursor/mcp.json`, or `.cursor/mcp.json` for one project:

```json
{
  "mcpServers": {
    "tuya-sharing": {
      "type": "stdio",
      "command": "/full/path/to/tuya-sharing-mcp"
    }
  }
}
```

## Tools

| Tool            | Access     | What it does                                                            |
| --------------- | ---------- | ----------------------------------------------------------------------- |
| `list_accounts` | read       | Connected app accounts                                                  |
| `list_homes`    | read       | Homes of each account                                                   |
| `list_devices`  | read       | Devices with online state and status; filter by `account` and `home`    |
| `get_device`    | read       | Room, product, status and the commands (data points) the device accepts |
| `send_commands` | **change** | Set data points, e.g. `[{"code": "switch_led", "value": true}]`         |
| `list_scenes`   | read       | Tap-to-run scenes of each home                                          |
| `run_scene`     | **change** | Run a tap-to-run scene                                                  |

`get_device` and `send_commands` take the device `id` from `list_devices`. `run_scene` takes `account`, `home_id` and
`scene_id` from `list_scenes`.

## Configuration

Nothing is required. Environment variables:

| Variable              | Default                                    | Purpose                     |
| --------------------- | ------------------------------------------ | --------------------------- |
| `TUYA_SHARING_CONFIG` | `~/.config/tuya-sharing-mcp/accounts.json` | Where the logins are stored |

## How it works

1. `login` asks Tuya for a QR code, using the client ID of the Home Assistant Tuya integration, and waits until you
   confirm it in the app.
2. The tokens are stored per account. The SDK refreshes them, and the server saves the new ones.
3. Before sending a command the server reads which data points the device accepts and refuses unknown codes.

It connects to `apigw.iotbing.com` for the login and then to the regional Tuya endpoint of your account.

## Limits

- Branded Tuya apps do not work. The API issues a QR code for them, but the app refuses it with "Please use the
  designated APP to scan the code to log in". This was seen with Kojima Home. To use such devices here, pair them in
  Smart Life.
- Only what the Tuya cloud exposes for a device is available, which can be less than the app shows.
- There is no local control: commands go through the cloud even if the device is next to you.

## Security and revoking access

The tokens give access to the homes and devices of each connected account. They are kept in plain text in
`~/.config/tuya-sharing-mcp/accounts.json`, readable only by your user (mode `0600`). Do not share or commit this file.
If the folder does not exist, the server creates it with mode `0700`; it does not change the permissions of an existing
folder.

To cut off access, run `logout` with the name of the account:

```bash
tuya-sharing-mcp logout my-home
```

It asks Tuya to expire the login, the same request Home Assistant sends when you remove its Tuya integration, and then
deletes the account from the file. If Tuya does not confirm, the account is kept and the command says so; `--local`
deletes it from your computer without asking Tuya, which leaves the tokens valid there.

To report a vulnerability, see the [security policy](https://github.com/oviron/.github/blob/main/SECURITY.md).

## Update and uninstall

```bash
uv tool upgrade tuya-sharing-mcp
```

Restart the client afterwards. What changed is in the [changelog](CHANGELOG.md).

To remove everything, including the stored login:

```bash
claude mcp remove --scope user tuya-sharing   # or: codex mcp remove tuya-sharing
tuya-sharing-mcp logout my-home                # for each account
uv tool uninstall tuya-sharing-mcp
rm -r ~/.config/tuya-sharing-mcp
```

Without `logout`, uninstalling does not end the login at Tuya; see [above](#security-and-revoking-access).

## Troubleshooting

| Message                              | What to do                                                                                                                                     |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `no accounts configured`             | Run `tuya-sharing-mcp login my-home --app smartlife --user-code YOUR_CODE`, see [Sign in](#sign-in).                                           |
| `QR login refused for app ...`       | Check `--app` (`smartlife` or `tuyaSmart`, case matters) and the user code.                                                                    |
| `Please use the designated APP`      | You scanned the code in another app. Use the one named in `--app`; branded apps are not supported.                                             |
| `QR login was not confirmed in time` | Run `login` again, with a larger `--timeout` if you need more time.                                                                            |
| `device does not accept ...`         | The message lists the accepted codes. Value ranges are in `get_device` under `functions`.                                                      |
| `Tuya did not end the login`         | The account is kept so that you can try `logout` again. `logout NAME --local` removes it from this computer only.                              |
| `Tuya refused: CODE ...`             | Tuya's own code and text. If it is about the token or the login, run `login` again with the same name and restart the MCP server.              |
| `request to Tuya failed: ...`        | No connection to Tuya, or no answer in time. Check the network. A command or scene may still have run: look at the device before repeating it. |

If the client cannot start the server at all, use the full path to the command, as in the Claude Desktop example.

## Development

```bash
git clone https://github.com/oviron/tuya-sharing-mcp
cd tuya-sharing-mcp
uv run pytest                            # offline, no account needed
uv run --with 'mcp<2' python -m pytest   # the same with MCP SDK 1.x
uv run ruff check . && uv run ruff format --check .
uv build
```

A `v*` tag builds the package and publishes the GitHub release.
[Contributing guide](https://github.com/oviron/.github/blob/main/CONTRIBUTING.md).

## Related projects

- [yandex-station-mcp](https://github.com/oviron/yandex-station-mcp): speech, Alice commands and volume on Yandex
  Stations.
- [xiaomi-cloud-mcp](https://github.com/oviron/xiaomi-cloud-mcp): Xiaomi Mi Home devices, such as Yeelight and Mijia.
- [yandex-iot-mcp](https://github.com/oviron/yandex-iot-mcp): Yandex Smart Home devices, groups and scenarios through
  the official API.
- [dreame-cli](https://github.com/oviron/dreame-cli): CLI and MCP server for Dreame robot vacuums.

## License and credits

[MIT](LICENSE). Built on [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk) (MIT) by Tuya.
