"""Prepare corresponding sources and licenses for the shared native builder.

:copyright: (c) 2026 by Jack Powell.
:license: MPL-2.0, see LICENSE for more details.
"""

from pathlib import Path

from package_sources import download_library_source, package_sources


def prepare_release_resources(library_source: Path | None = None) -> Path:
    """Stage resources separately from PyInstaller's managed output directory."""
    destination = Path(__file__).resolve().parents[1] / "build" / "release-resources"
    package_sources(destination, library_source or download_library_source(destination))
    return destination


if __name__ == "__main__":
    prepare_release_resources()
