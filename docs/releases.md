# Building and releasing

The release workflow follows uc-intg-demo and calls
[uc-intg-build's shared workflow](https://github.com/JackJPowell/uc-intg-build/blob/v1/.github/workflows/build.yml)
at `@v1`. Python 3.14 comes from `.python-version`; `pyproject.toml` and `uv.lock`
remain the shared dependency definitions. Commit both after changing dependencies.
Local commands and Docker use `--locked`; the shared builder checks the lock and
installs isolated environments for its test, lint, typing and build groups.

## Release inputs

Keep `driver.json`, the project version in `pyproject.toml`, and the matching
`CHANGELOG.md` section aligned. Run `uv lock` and commit the release changes.
Run `bash setup.sh` once per clone to install the local version-check hook.

Push a matching `v` tag for releases. Manual **Build & Release** dispatches run
build validation without publishing, using the shared workflow's defaults.
No manual input overrides are configured, matching uc-intg-demo. The shared
builder verifies a release tag names the tested commit and rejects an existing
release. It never creates a missing tag.

The shared workflow runs CI, builds and validates the ARM64 archive, then performs
publication preflight, Docker publication and GitHub release publication. Release
notes use the matching changelog entry. Images remain at
`ghcr.io/jackjpowell/uc-intg-psn` for `linux/amd64` and `linux/arm64`. Stable
releases publish the exact Git tag and `latest`; prereleases publish only their
exact tag. The former extra unprefixed version image tag is no longer generated.

## Native packaging

`build.yml` passes the PSN-specific options as a JSON argument array:

```text
--strip
--collect-all zeroconf
--collect-all playdirector
--hidden-import pyremoteplay.takion_pb2
--collect-binaries Cryptodome
--exclude-module pyremoteplay.gui
--exclude-module pyremoteplay.gamepad
```

The shared builder owns `--clean`, `--onedir`, `--name driver`, and output paths.
The caller supplies only `pyinstaller-args`, matching uc-intg-demo. Repository
`uc-intg-psn` gives the default integration name `psn`, entry point
`intg-psn/driver.py`, and image `ghcr.io/jackjpowell/uc-intg-psn`, so overrides
are unnecessary. Archives now use `uc-intg-psn-<version>-aarch64.tar.gz` rather
than the previous `uc-intg-psn_driver-...` filename. Metadata identity remains
`psn_driver`, including the `psn_driver.hash` checksum filename.

`.uc-build.toml` installs the compiler needed by netifaces and runs
`tools/prepare_build.py` after dependency installation. This reuses the existing
source packager, downloads the exact installed playdirector source from the lock,
and verifies its SHA-256. The resulting source and license directories are staged
under `data/sources/` and `data/licenses/`, as required by the shared archive
validator. `required-resources` prevents a release omitting these assets. Docker
continues to bundle the same sources and licenses under `/app/sources` and
`/app/licenses`.

The installation archive contains `driver.json`, `bin/driver`, `bin/_internal/`,
and `data/`. Executable permissions are preserved. The shared checksum asset is
`psn_driver.hash`, containing the standard `<digest>  <archive basename>` line.
This replaces the old additional `sha256` prefix, so external checksum consumers
must use the shared builder's standard SHA-256 format.

The current shared v1 workflow uses `ubuntu-24.04-arm` and rejects any ELF file
requiring GLIBC symbols above **2.38**. This replaces the former local
`ubuntu-22.04-arm` job. Keep the default 2.38 ceiling: a successful build on a
newer runner is not sufficient, and incompatible interpreter, bootloader or native
libraries must fail validation. Validate the accepted artifact on the target
device before releasing. See the
[shared builder configuration](https://github.com/JackJPowell/uc-intg-build/blob/v1/docs/configuration.md)
and [PyInstaller compatibility guidance](https://www.pyinstaller.org/en/stable/usage.html#making-gnu-linux-apps-forward-compatible).

## Local Docker validation

```shell
docker build -t uc-intg-psn:local .
docker build -f dev/Dockerfile -t uc-intg-psn:dev-local .
docker compose -f dev/docker-compose.yml config --quiet
```

The production image installs runtime dependencies only, excluding the `dev` and
`build` groups. Compilers are needed for netifaces and remain outside the final
image. Dependencies are installed at image build time, never at startup. The
driver runs directly from source with its environment at `/opt/venv`. Use the
existing `/config` volume and port 9090. Production startup, the shell entrypoint,
and development reloads explicitly run `/opt/venv/bin/python`, so a stale `PATH`
cannot select a different Python. Remove persisted custom commands when upgrading,
or set the command to `/opt/venv/bin/python -u intg-psn/driver.py`. Keep the same
configuration volume when recreating containers. Local development uses `uv sync --locked` and
`uv run --locked` as described in the [development setup](../README.md#development).

Local validation must not publish images, push tags, or create releases. Validate
each supported Docker architecture separately; successful local x86_64 tests do
not replace ARM64 CI, glibc checks, or execution on a glibc 2.38 device.

Test both images with a PATH that excludes `/opt/venv/bin`, and test the development
image with the source bind-mounted at `/app`. Verify imports with the explicit
interpreter and confirm production excludes pytest, Ruff, mypy, and PyInstaller.
The development Compose service uses nodemon's explicit interpreter path and the
existing configuration directory. Do not run live validation against saved PSN
credentials or paired consoles; use an empty temporary configuration and disable
mDNS publishing for startup smoke tests.

See the [migration validation record](build_validation.md) for completed local
checks and the outstanding native ARM64 and device checks.
