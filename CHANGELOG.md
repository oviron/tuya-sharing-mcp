# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.2] - 2026-12-31

### Fixed

- A failed tool call tells the agent the reason: Tuya's refusal with its code, a network failure, an HTTP error. With MCP SDK 2.x the agent saw only `Error executing tool`. The text of a network failure leaves out the request URL, which can hold a token.

## [0.1.1] - 2026-12-31

### Added

- `logout` ends a login at Tuya and removes the account; `--local` removes it from this computer only.
- The server reports its version to the client.

### Fixed

- Saving the login no longer changes the permissions of an existing folder, for example one set in `TUYA_SHARING_CONFIG`. A folder the server creates still gets mode `0700`.
- The lower bound of the MCP SDK is 1.21.1. Older versions were allowed but do not start with current Pydantic.
- README: corrected the advice for an expired login and other details.

## [0.1.0] - 2026-12-31

First release.

### Added

- `list_accounts`, `list_homes`, `list_devices` and `get_device`: devices of Smart Life and Tuya Smart across several accounts.
- `send_commands`: set the data points a device accepts; unknown codes are refused before sending.
- `list_scenes` and `run_scene`: tap-to-run scenes.
- `login` by QR code without a Tuya developer account, with `--png` and `--timeout`; `accounts` lists the stored ones. Tokens are refreshed and saved automatically.
- Support for MCP SDK 1.x and 2.x on Python 3.11 to 3.14.

[Unreleased]: https://github.com/oviron/tuya-sharing-mcp/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/oviron/tuya-sharing-mcp/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/oviron/tuya-sharing-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/oviron/tuya-sharing-mcp/releases/tag/v0.1.0
