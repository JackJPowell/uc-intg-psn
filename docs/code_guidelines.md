# Code Style

- Code line length: 120
- Use double quotes as default (don't mix and match for simple quoting, checked with pylint).
- `pyproject.toml` follows uc-intg-demo: Ruff targets Python 3.11 with a 120-character
  line length and E4/E7/E9/F/I rules; ty checks the integration with Python 3.11 semantics.
- First-party imports and test paths are adapted to `intg-psn`.
- `test`, `lint`, `typing`, and `build` groups are included by `dev`.
- Legacy lint tools remain available in the `lint` group. Their removed standalone
  configuration files are no longer included in source packages.

## Tooling

Install all code linting tools:

```shell
uv sync --locked
```

### Verify

CI runs Ruff lint, formatting checks, and pytest on relevant pushes and pull requests.
They can also be run anytime on a local developer machine:
```shell
uv run --locked ruff check intg-psn
uv run --locked ruff format intg-psn --check
uv run --locked pytest
uv run --locked ty check
```

ty checks the integration's SDK callbacks, command maps, asynchronous worker
results and history models. Its source scope and module root are `intg-psn`.
Legacy type-ignore comments do not suppress diagnostics, and no rules are globally
disabled. Run `uv run --locked ty check` from the repository root.

Both release CI and the standalone formatting workflow run ty. Release CI uses
uc-intg-build v1.0.1 with `ci.type-checker = "ty"` in `.uc-build.toml`; the builder
installs the typing dependency group and runs `ty check` with the project settings.

The existing additional development tools are also installed:

```shell
uv run --locked pylint intg-psn
uv run --locked flake8 intg-psn --count --show-source --statistics
uv run --locked isort intg-psn/. --check --verbose
uv run --locked black intg-psn --check --verbose --line-length 120
```

Linting integration in PyCharm/IntelliJ IDEA:
1. Install plugin [Pylint](https://plugins.jetbrains.com/plugin/11084-pylint)
2. Open Pylint window and run a scan: `Check Module` or `Check Current File`

### Format Code
```shell
uv run --locked black intg-psn --line-length 120
```

PyCharm/IntelliJ IDEA integration:
1. Go to `Preferences or Settings -> Tools -> Black`
2. Configure:
- Python interpreter
- Use Black formatter: `On code reformat` & optionally `On save`
- Arguments: `--line-length 120`

### Sort Imports

```shell
uv run --locked isort intg-psn/.
```
