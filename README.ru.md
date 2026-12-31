<div align="center">

<a href="https://github.com/oviron/tuya-sharing-mcp"><img src="https://raw.githubusercontent.com/oviron/oviron/main/brand/banner-tuya-sharing-mcp.jpg" alt="Tuya Sharing MCP: устройства Smart Life как инструменты, без аккаунта разработчика" width="100%"></a>

[English](README.md) · **Русский**

<p>
<a href="https://github.com/oviron/tuya-sharing-mcp/releases/latest"><img src="https://img.shields.io/github/v/release/oviron/tuya-sharing-mcp?style=flat-square&labelColor=162B3D&color=FF7A6E" alt="Последний релиз"></a>
<a href="https://github.com/oviron/tuya-sharing-mcp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/oviron/tuya-sharing-mcp/ci.yml?branch=main&label=CI&style=flat-square&labelColor=162B3D" alt="CI"></a>
<img src="https://img.shields.io/badge/python-3.11--3.14-2B6CB0?style=flat-square&labelColor=162B3D" alt="Python 3.11-3.14">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2B6CB0?style=flat-square&labelColor=162B3D" alt="Лицензия MIT"></a>
</p>

</div>

# tuya-sharing-mcp

MCP-сервер, через который ИИ-агент видит устройства Tuya из приложений **Smart Life** и **Tuya Smart** и управляет ими —
без аккаунта разработчика Tuya.

Он использует официальный [`tuya-device-sharing-sdk`](https://github.com/tuya/tuya-device-sharing-sdk) и тот же вход по
QR-коду, что и интеграция Tuya в Home Assistant: не нужны ни проект на платформе IoT, ни access ID и secret, ни пробная
подписка. Можно подключить несколько аккаунтов сразу, списки собираются по всем.

**Статус:** бета. Python 3.11–3.14, MCP SDK 1.x и 2.x; в CI проверяется на Linux и macOS, на Windows не проверялся.
Неофициальный проект: с Tuya не связан.

## Пример

> Лампа в коридоре горит? Выключи.

Агент вызывает (пример, названия вымышлены):

```text
list_devices()
  -> [{"account": "my-home", "home": "Дом", "id": "bf0example", "name": "Лампа в коридоре", "category": "dj",
       "product": "Bulb", "online": true, "sub_device": false, "status": {"switch_led": true}}]
send_commands(device_id="bf0example", commands=[{"code": "switch_led", "value": false}])
  -> {"account": "my-home", "device_id": "bf0example",
      "sent": [{"code": "switch_led", "value": false}], "result": true}
```

## Что сервер читает и что меняет

- **Читает:** подключённые аккаунты, дома, устройства с их состоянием, сценарии «нажать и запустить» (tap-to-run).
- **Меняет:** любые параметры, которые принимает устройство (в Tuya они называются точками данных: питание, яркость,
  режим), и всё, что делает запущенный сценарий.
- **Никогда не возвращает:** токены и локальные ключи устройств. `get_device` сообщает только, есть ли локальный ключ.

Ответы инструментов получают ваш MCP-клиент и языковая модель, с которой он работает. Инструменты, которые что-то
меняют, помечены особо, чтобы клиент мог спрашивать вас перед каждым вызовом.

## Установка

Нужны [uv](https://docs.astral.sh/uv/getting-started/installation/) и Git. Если подходящего Python нет, uv скачает его
сам.

```bash
uv tool install git+https://github.com/oviron/tuya-sharing-mcp
```

Если после этого терминал не находит команду, выполните `uv tool update-shell` и откройте новое окно.

Чтобы остаться на одной версии, добавьте в конец адреса её тег: `@v0.1.2`. В
[релизах](https://github.com/oviron/tuya-sharing-mcp/releases) лежат также wheel, `SHA256SUMS` и подтверждение сборки,
которое можно проверить через GitHub CLI:

```bash
gh release download v0.1.2 --repo oviron/tuya-sharing-mcp --pattern '*.whl'
gh attestation verify tuya_sharing_mcp-0.1.2-py3-none-any.whl --repo oviron/tuya-sharing-mcp
```

## Вход

Найдите код пользователя в приложении: **Профиль > Настройки > Учетная запись и безопасность > Код пользователя**.
Затем:

```bash
tuya-sharing-mcp login my-home --app smartlife --user-code ВАШ_КОД
tuya-sharing-mcp accounts
```

`my-home` — имя аккаунта, его придумываете вы; `--app` — `smartlife` для Smart Life или `tuyaSmart` для Tuya Smart.
Команда напечатает QR-код. В приложении откройте **Профиль**, нажмите значок сканера справа вверху, отсканируйте код и
подтвердите вход. `--png qr.png` сохранит код картинкой, `--timeout` задаёт время ожидания в секундах (по умолчанию
600).

Чтобы добавить ещё один аккаунт, повторите вход с другим именем. `accounts` показывает сохранённые. Если вы вошли заново
под уже занятым именем, перезапустите MCP-сервер или клиент.

Токены хранятся в `~/.config/tuya-sharing-mcp/accounts.json`, см. [Безопасность](#безопасность-и-отзыв-доступа).

## Подключение клиента

MCP-клиент — это программа, в которой работает агент. Она сама запускает сервер и общается с ним через stdio.

**Claude Code**

```bash
claude mcp add --scope user tuya-sharing -- tuya-sharing-mcp
```

**Codex**

```bash
codex mcp add tuya-sharing -- tuya-sharing-mcp
```

или в `~/.codex/config.toml`:

```toml
[mcp_servers.tuya-sharing]
command = "tuya-sharing-mcp"
```

**Claude Desktop**

Откройте **Settings > Developer > Edit Config**, добавьте сервер в `claude_desktop_config.json`, затем полностью
закройте и снова откройте приложение. Настольные приложения часто не видят `PATH` терминала, поэтому укажите полный
путь: его выведет `which tuya-sharing-mcp`.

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

В `~/.cursor/mcp.json` или, для одного проекта, в `.cursor/mcp.json`:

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

## Инструменты

| Инструмент      | Доступ        | Что делает                                                                        |
| --------------- | ------------- | --------------------------------------------------------------------------------- |
| `list_accounts` | чтение        | Подключённые аккаунты приложений                                                  |
| `list_homes`    | чтение        | Дома каждого аккаунта                                                             |
| `list_devices`  | чтение        | Устройства с состоянием; фильтры `account` и `home`                               |
| `get_device`    | чтение        | Комната, модель, состояние и команды (точки данных), которые принимает устройство |
| `send_commands` | **изменение** | Задать точки данных, например `[{"code": "switch_led", "value": true}]`           |
| `list_scenes`   | чтение        | Сценарии tap-to-run каждого дома                                                  |
| `run_scene`     | **изменение** | Запустить сценарий tap-to-run                                                     |

`get_device` и `send_commands` принимают `id` устройства из `list_devices`, а `run_scene` — `account`, `home_id` и
`scene_id` из `list_scenes`.

## Настройка

Обязательных настроек нет. Переменные окружения:

| Переменная            | По умолчанию                               | Назначение          |
| --------------------- | ------------------------------------------ | ------------------- |
| `TUYA_SHARING_CONFIG` | `~/.config/tuya-sharing-mcp/accounts.json` | Где хранятся токены |

## Как это работает

1. `login` запрашивает у Tuya QR-код с client ID интеграции Tuya из Home Assistant и ждёт подтверждения в приложении.
2. Токены хранятся отдельно для каждого аккаунта. SDK обновляет их, а сервер сохраняет новые.
3. Перед отправкой команды сервер читает, какие точки данных принимает устройство, и отклоняет неизвестные коды.

Сервер обращается к `apigw.iotbing.com` при входе, а затем к региональному адресу Tuya вашего аккаунта.

## Ограничения

- Фирменные приложения на базе Tuya не работают. API выдаёт для них QR-код, но приложение отвечает «Please use the
  designated APP to scan the code to log in». Так ведёт себя Kojima Home. Чтобы управлять такими устройствами отсюда,
  привяжите их к Smart Life.
- Доступно только то, что отдаёт по устройству облако Tuya; это может быть меньше, чем в приложении.
- Локального управления нет: команды идут через облако, даже если устройство рядом.

## Безопасность и отзыв доступа

Токены дают доступ к домам и устройствам каждого подключённого аккаунта. Они лежат открытым текстом в
`~/.config/tuya-sharing-mcp/accounts.json`, читать файл может только ваш пользователь (права `0600`). Не передавайте
этот файл и не добавляйте его в git. Если каталога нет, сервер создаёт его с правами `0700`; права существующего
каталога он не меняет.

Чтобы закрыть доступ, выполните `logout` с именем аккаунта:

```bash
tuya-sharing-mcp logout my-home
```

Команда просит Tuya отозвать токены — тем же запросом, что Home Assistant при удалении интеграции Tuya, — и затем
удаляет аккаунт из файла. Если Tuya не подтвердила, аккаунт остаётся, и команда об этом сообщает; `--local` удаляет его
с вашего компьютера без обращения к Tuya, токены при этом остаются действующими.

Как сообщить об уязвимости — в [политике безопасности](https://github.com/oviron/.github/blob/main/SECURITY.md).

## Обновление и удаление

```bash
uv tool upgrade tuya-sharing-mcp
```

После обновления перезапустите клиент. Что изменилось — в [CHANGELOG](CHANGELOG.md) (на английском).

Чтобы удалить всё вместе с сохранёнными токенами:

```bash
claude mcp remove --scope user tuya-sharing   # или: codex mcp remove tuya-sharing
tuya-sharing-mcp logout my-home                # для каждого аккаунта
uv tool uninstall tuya-sharing-mcp
rm -r ~/.config/tuya-sharing-mcp
```

Без `logout` токены продолжат действовать на стороне Tuya; об этом — [выше](#безопасность-и-отзыв-доступа).

## Если что-то не работает

| Сообщение                            | Что делать                                                                                                                                               |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `no accounts configured`             | Выполните `tuya-sharing-mcp login my-home --app smartlife --user-code ВАШ_КОД`, см. [Вход](#вход).                                                       |
| `QR login refused for app ...`       | Проверьте `--app` (`smartlife` или `tuyaSmart`, регистр важен) и код пользователя.                                                                       |
| `Please use the designated APP`      | Код отсканирован другим приложением. Нужно то, что указано в `--app`; фирменные приложения не поддерживаются.                                            |
| `QR login was not confirmed in time` | Запустите `login` ещё раз; если не хватает времени, увеличьте `--timeout`.                                                                               |
| `device does not accept ...`         | В сообщении перечислены допустимые коды. Диапазоны значений — в `get_device`, поле `functions`.                                                          |
| `Tuya did not end the login`         | Аккаунт сохранён, чтобы можно было повторить `logout`. `logout ИМЯ --local` удалит его только с этого компьютера.                                        |
| `Tuya refused: КОД ...`              | Код и текст самой Tuya. Если речь о токене или входе, выполните `login` с тем же именем и перезапустите MCP-сервер.                                      |
| `request to Tuya failed: ...`        | Нет связи с Tuya или ответ не пришёл вовремя. Проверьте сеть. Команда или сценарий могли выполниться: перед повтором посмотрите на состояние устройства. |

Если клиент вообще не может запустить сервер, укажите полный путь к команде, как в примере для Claude Desktop.

## Разработка

```bash
git clone https://github.com/oviron/tuya-sharing-mcp
cd tuya-sharing-mcp
uv run pytest                            # без сети и аккаунта
uv run --with 'mcp<2' python -m pytest   # то же с MCP SDK 1.x
uv run ruff check . && uv run ruff format --check .
uv build
```

При отправке тега `v*` GitHub Actions собирает пакет и публикует релиз.
[Как участвовать](https://github.com/oviron/.github/blob/main/CONTRIBUTING.md).

## Связанные проекты

- [yandex-station-mcp](https://github.com/oviron/yandex-station-mcp): речь, команды Алисе и громкость на Яндекс
  Станциях.
- [xiaomi-cloud-mcp](https://github.com/oviron/xiaomi-cloud-mcp): устройства Xiaomi Mi Home, например Yeelight и Mijia.
- [yandex-iot-mcp](https://github.com/oviron/yandex-iot-mcp): устройства, группы и сценарии Умного дома Яндекса через
  официальный API.
- [dreame-cli](https://github.com/oviron/dreame-cli): CLI и MCP-сервер для роботов-пылесосов Dreame.

## Лицензия и благодарности

[MIT](LICENSE). Основано на [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk) (MIT) от Tuya.
