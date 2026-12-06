# Contributing

First off, thanks for taking the time to contribute!

Use Python 3.14 and uv 0.13.10. Run `uv sync --locked` to install the runtime and
development dependencies, then `bash setup.sh` once per clone to enable the local
version-check hook. It checks release tags against `driver.json` and
`pyproject.toml`. See [development setup](README.md#development),
[code guidelines](docs/code_guidelines.md), and [release instructions](docs/releases.md).

Declare dependency changes with `uv add LIBRARY` or `uv add --dev TOOL` and
commit `pyproject.toml` and `uv.lock` together. Packaging-only tools belong in the
`build` group (`uv add --group build TOOL`). Run `uv lock` after editing the
manifest directly. Locked commands fail when the manifest is stale; newly
published versions alone do not replace compatible pins. Use
`uv lock --upgrade-package PACKAGE` for an intentional upgrade.

Found a bug, typo, missing feature or a description that doesn't make sense or needs clarification?
Great, please let us know!

### Bug Reports :bug:

If you find a bug, please search for it first in the [Issues of this repository](https://github.com/jackjpowell/uc-intg-psn/issues),
and also in our common [feature and bugtracker repository for Remote Two](https://github.com/jackjpowell/feature-and-bug-tracker/issues).
If it isn't already tracked, [create a new issue](https://github.com/jackjpowell/uc-intg-psn/issues/new).

### New Features :bulb:

If you'd like to see or add new functionality to the library, describe the problem you want to solve in a
[new Issue](https://github.com/jackjpowell/uc-intg-psn/issues/new).

### Contributing Code :bulb:

1. Fork the repo.

2. Make your changes or enhancements (preferably on a feature-branch).

   Contributed code must be licensed under the [Mozilla Public License 2.0](https://choosealicense.com/licenses/mpl-2.0/),
   or a compatible license, if existing parts of other projects are reused (e.g. MIT licensed code).  
   It is required to add a boilerplate copyright notice to the top of each file:

    ```
    """
    {fileheader}
   
    :copyright: (c) {year} {person OR org} <{email}>
    :license: MPL-2.0, see LICENSE for more details.
    """
    ```

3. Make sure your changes follow the project's code style and the lints pass described in [Code Style](docs/code_guidelines.md).

4. Push to your fork.

5. Submit a pull request.

At this point we will review the PR and give constructive feedback.  
This is a time for discussion and improvements, and making the necessary changes will be required before we can
merge the contribution.

### Feedback :speech_balloon:

There are a few different ways to provide feedback:

- [Create a new issue](https://github.com/jackjpowell/uc-intg-psn/issues/new)
- [Chat with me in the Discord channel](http://unfolded.chat/)
