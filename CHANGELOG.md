# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-31

First release.

### Added

- `list_accounts`, `list_homes`, `list_devices` and `get_device`: devices of Smart Life and Tuya Smart across several
  accounts.
- `send_commands`: set the data points a device accepts; unknown codes are refused before sending.
- `list_scenes` and `run_scene`: tap-to-run scenes.
- `login` by QR code without a Tuya developer account, with `--png` and `--timeout`; `accounts` lists the stored ones.
  Tokens are refreshed and saved automatically.
- Support for MCP SDK 1.x and 2.x on Python 3.11 to 3.14.

[Unreleased]: https://github.com/oviron/tuya-sharing-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/oviron/tuya-sharing-mcp/releases/tag/v0.1.0
