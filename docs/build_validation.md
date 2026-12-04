# Build validation — 2026-12-03

The release caller now matches uc-intg-demo: it uses
`JackJPowell/uc-intg-build/.github/workflows/build.yml@v1` and supplies only the
PSN-specific `pyinstaller-args`. The shared v1 implementation was inspected at
commit `84bd788dd105aee73b01513dc6a2a3bb7afbe6c4` and used for local validation.
Runtime dependency constraints are unchanged. No images were published, Git tags
created, releases created, or live PSN/console commands sent. Temporary validation
environments preserved the developer's existing `.venv`.

| Check | Result |
| --- | --- |
| Mypy with the requested strict project defaults | Passed: no issues in 11 source files |
| Ruff lint and formatting on integration, tests and tools | Passed |
| Existing tests and the shared-workflow contract | 148 passed; obsolete tests for the removed local release scripts were replaced |
| Lock consistency, workflow YAML, input schema, JSON argument array and Bash syntax | Passed |
| Default integration/image names and entrypoint | Shared helper resolves `psn`, `ghcr.io/jackjpowell/uc-intg-psn`, and `intg-psn/driver.py` from the repository name |
| Release policy | Shared helper accepts matching tag releases, leaves ordinary manual dispatches unpublished, and rejects mismatched tags |
| PyInstaller using the shared argument array and executable name `driver` | Passed on local x86_64 with Python 3.14 |
| Frozen driver startup | Passed with empty configuration, disabled mDNS and a temporary loopback port |
| Preparation hook | Passed; the installed playdirector source was downloaded using its locked URL and verified SHA-256 |
| Shared archive staging | Passed; required source/license assets under `data/`, executable permissions, size and metadata validated |
| Shared checksum | Passed: standard `<digest>  <archive basename>` line in `psn_driver.hash` |
| Production ELF gate | Correctly rejects the local x86_64 smoke archive as non-AArch64 |

Mypy errors were resolved through annotations, typed SDK callbacks and history
models, string-keyed command maps, and narrowing optional client/setup state.
Narrow `import-untyped` comments cover requests and the playdirector/pyremoteplay
modules that lack typing metadata. Application diagnostics remain enabled,
including `disallow_untyped_defs` and `warn_unused_ignores`.

The caller uses the shared defaults rather than separate image, entrypoint,
name, release or glibc overrides. As a result, archives use
`uc-intg-psn-<version>-aarch64.tar.gz`; metadata identity and the checksum filename
still use `psn_driver`. Manual dispatches validate builds; matching tag pushes
publish. The shared builder's standard checksum and `data/` resource layout
replace the former checksum prefix and top-level source/license directories.

Earlier migration checks passed clean Python 3.14 runtime/dev/build installs,
production and development Docker builds for AMD64/ARM64, Compose validation,
and isolated stale-PATH startup checks, including development bind mounts and
nodemon. Those Dockerfiles are unchanged by this typing/workflow follow-up.

Native ARM64 execution of the new reusable workflow and a glibc 2.38 target-device
test remain unavailable locally. The shared workflow currently builds on
`ubuntu-24.04-arm` and enforces its default GLIBC symbol ceiling of 2.38. The gate
must reject incompatible interpreter, bootloader or native libraries; it has not
been disabled or raised. Local x86_64 builds and emulated Docker tests do not
establish native device compatibility, and local smoke archives must not be
released.

See the [shared builder configuration](https://github.com/JackJPowell/uc-intg-build/blob/v1/docs/configuration.md)
and the project's [release instructions](releases.md).
