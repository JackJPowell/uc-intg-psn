[![Discord](https://badgen.net/discord/online-members/zGVYf58)](https://discord.gg/zGVYf58)
![GitHub Release](https://img.shields.io/github/v/release/jackjpowell/uc-intg-psn)
![GitHub Downloads (all assets, all releases)](https://img.shields.io/github/downloads/jackjpowell/uc-intg-psn/total)
<a href="#"><img src="https://img.shields.io/maintenance/yes/2026.svg"></a>
[![Buy Me A Coffee](https://img.shields.io/badge/Buy_Me_A_Coffee&nbsp;☕-FFDD00?logo=buy-me-a-coffee&logoColor=white&labelColor=grey)](https://buymeacoffee.com/jackpowell)

# PlayStation Network integration for Unfolded Circle Remotes

Using [uc-integration-api](https://github.com/aitatoi/integration-python-library)

The driver connects PlayStation Network and optional local PS4/PS5 Remote Play control to the Unfolded Circle Remote Two/3.

## Features

- A game browser with played history, installed PS5 titles, playtime and game details.
- Direct PS5 game launching through Sony's authenticated cloud command service.
- Local wake/rest, navigation and controller buttons through playdirector 0.4.
- Media player, Remote controller, power switch, a profile selector and twelve sensors when PSN and a console are configured.
- Current-game total historical playtime and last-played sensors.
- PSN-only viewing or account-ID-only local controls; local commands remain available when PSN authentication expires.

Choose **PSN and console controls** during setup for the recommended path. Setup includes links to sign in to PSN and retrieve an NPSSO token, obtains your account ID automatically, then searches the local network for consoles. Select your console and enter the eight-digit Remote Play PIN from its settings. If multiple cloud consoles need to be distinguished, select one by name; no console DUID entry is needed. **PSN only** skips discovery and pairing. **Console controls without PSN** is an advanced path for users who already have their numeric/Base64 account ID. Updating credentials preserves existing IDs and pairing; additional profiles can be registered through device setup. Existing playdirector pairing records are converted after checking the console's LAN identity.

To add another PS5, open the integration's configuration and choose **Add a new device**, then **PSN and console controls**. Select the saved PSN account and leave the token blank to reuse it, discover the second console, and enter that console's pairing PIN. If your PSN account lists multiple PS5s, choose the matching console for game launching. Each console receives its own entities and pairing. The additional controller pairing option under **Update information for selected device** is for another pairing on the same console.

The pairing screen lets you correct the console IP address if discovery chose the wrong console or its address changed. Cloud consoles already selected for another device are marked; skip cloud selection if your new PS5 is missing. To correct a saved game-launch selection, choose **Update information for selected device**, then **PSN and console controls**, and select **Change console used for game launching**. This preserves the Remote Play pairing.

Installed titles and direct launching require PSN connectivity. Inventory includes games and apps and is unavailable when Sony omits it. The profile selector chooses saved console pairings, not arbitrary console users. Both collections are available directly in the media browser.

Local control uses [playdirector](https://github.com/JackJPowell/playdirector), installed from PyPI. See [third-party notices](THIRD_PARTY_NOTICES.md) for its GPL-3.0-only license and source.

Sensor tiles use compact labels: **Game**, **PSN login**, **Remote Play**, and **Trophy progress**. Their full names still identify the console. PSN devices automatically provide two game statistics sensors. These use the same cached PSN history as the game browser, refreshed every five minutes while a game is active. **Current game total playtime** is the account’s historical total for that title, not elapsed time in the current session. **Last played** is Sony’s recorded timestamp for the current title. PSN history may lag behind live play; values are unknown when no game is active or history is unavailable.

## Usage
The simpliest way to get started is by uploading this integration to your unfolded circle remote. You'll find the option on the integration tab in the web configurator. Simply upload the .tar.gz file attached to the release. This option is nice and doesn't require a separate docker instance to host the package. However, upgrading is a fully manual process. To help with this, a docker image is also provided that allows you to run it externally from the remote and easily upgrade when new versions are released. 

### Docker
```
docker run -d --name=uc-intg-psn  --network host -v $(pwd)/<local_directory>:/config --restart unless-stopped ghcr.io/jackjpowell/uc-intg-psn:latest
```

### Docker Compose
```
services:
  uc-intg-psn:
    image: ghcr.io/jackjpowell/uc-intg-psn:latest
    container_name: uc-intg-psn
    network_mode: host
    volumes:
      - ./<local_directory>:/config
    environment:
      - UC_INTEGRATION_HTTP_PORT=9090
    restart: unless-stopped
```

Container startup uses `/opt/venv/bin/python` explicitly. After upgrading an existing
deployment, remove any persisted custom startup command or set it to
`/opt/venv/bin/python -u intg-psn/driver.py`. Recreate the container with the same
configuration volume so saved credentials and console pairings are preserved.

## Development

Install Python 3.14 and [uv](https://docs.astral.sh/uv/getting-started/installation/)
0.13.10, then prepare the environment and optional local version-check hook:

```shell
uv sync --locked
bash setup.sh
uv run --locked python intg-psn/driver.py
```

The driver uses the existing `UC_CONFIG_HOME`, discovery settings, and HTTP port
9090. Use a separate configuration directory and avoid running two copies on the
same port. See [code guidelines](docs/code_guidelines.md) for checks and
[release instructions](docs/releases.md) for builds.

`pyproject.toml` defines dependencies and `uv.lock` records preferred versions for
local development, CI, and Docker. Use `uv add LIBRARY` or `uv add --dev TOOL` to
change dependencies and commit both files. `uv sync --locked` and `uv run --locked`
fail if the manifest and lockfile disagree. Run `uv lock` after editing dependency
declarations; upgrade a compatible pin deliberately with
`uv lock --upgrade-package PACKAGE`.

Production images install runtime dependencies only, using `/opt/venv`. Keep
`.python-version` and the Docker base images on the same Python version, and keep
the CI and Docker uv versions in sync. Rebuild the image after dependency changes.

A development image and reload configuration are provided in `dev/`:

```shell
docker compose -f dev/docker-compose.yml up --build
```

This mounts the source at `/app`, preserves configuration at `/config`, and uses
port 9090 with host networking. Stop any other instance using the same port or
configuration. Nodemon reloads Python changes using `/opt/venv/bin/python`; the
image's environment stays outside the source mount. Rebuild after changing
Python dependencies. Both Dockerfiles use Python 3.14 and the same committed lock.
