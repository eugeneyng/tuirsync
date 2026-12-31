# tuirsync

[Version 0.1.0](https://semver.org/)

[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![project_license][license-shield]][license-url]

## Table of contents

- [Introduction](#introduction)
  - [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Roadmap](#roadmap)
- [Contribute](#contribute)
  - [Contribute as a community](#contribute-as-a-community)
  - [Contribute as a developer](#contribute-as-a-developer)
  - [Donate](#donate)
- [Acknowledgements](#acknowledgements)
- [License](#license)

## Introduction

tuirsync is a terminal user interface for rsync. It puts two file browsers side by
side — a source and a destination — and lets you sync, copy, and manage files
between local and remote machines without writing rsync commands by hand.

Think of it as Midnight Commander's two-pane layout with rsync as the engine:
you browse both ends over SSH, pick what to sync, and review the transfer.

### Features

- Remote-to-remote transfers, relayed through the local machine (rsync
  supports two remote endpoints in a single invocation).
- Local ↔ remote and local ↔ local transfers using the same interface.
- Two connection panes with a source/destination selector.
- Lazy remote directory browsing over SSH.
- SSH connection profiles (saving and loading), stored in TOML.
- Per-pane file operations: copy, move, paste, and delete, with confirmation
  before deletes.
- Optional rsync flags: archive, compress, delete, dry-run, excludes, and
  bandwidth limit, with a live progress display.

## Installation

```sh
python3 -m venv venv
source venv/bin/activate
pip install -e .
```

This installs the `tuirsync` command. During development you also want the
test dependencies:

```sh
pip install -e ".[dev]"
```

Requirements: Python 3.11+, `rsync`, and an `ssh` client. Password
authentication is handled through OpenSSH's `SSH_ASKPASS` mechanism, so no
extra tools (such as `sshpass`) are required.

## Usage

```sh
tuirsync                 # or: python -m tuirsync
tuirsync --config /path/to/config.toml
```

Key bindings:

| Key | Action                          |
| --- | ------------------------------- |
| `m` | Open the menu                   |
| `s` | Swap the source/destination     |
| `x` | Start a transfer                |
| `r` | Refresh the focused trees       |
| `d` | Toggle dark/light theme         |
| `q` | Quit                            |

In each pane, choose a connection in the dropdown, browse the tree, and use the
**Copy**, **Move**, **Paste**, and **Delete** buttons below it. Copy and Move
place the selected item on the pane's clipboard; navigate to a target folder and
press **Paste**. Delete always asks for confirmation.

In the menu, **New Connection** stores a profile, **Load Connection** assigns
a saved profile to the source or destination pane, and **Change Config
Location** moves where the config file is stored.

A transfer runs between the currently highlighted folders in the two panes.
Press `x` (or choose **Transfer** in the menu) to open the transfer screen,
tick the rsync options you want, and start it. Progress and rsync output are
shown live.

## Configuration

On first run tuirsync asks where to store its configuration (default:
`~/.config/tuirsync/config.toml`). The chosen path is remembered in a small
pointer file next to the default location. You can override it with
`--config PATH` or the `TUIRSYNC_CONFIG` environment variable.

The config file uses TOML:

```toml
[profiles.server]
host = "example.com"
user = "eugene"
port = 22
password = "secret"
path = "/home/eugene"
```

A profile with an empty `host` represents the local machine. A built-in
**Local** entry is always available in each pane.

**Security:** passwords are stored in plaintext. tuirsync enforces mode `0700`
on the config directory and `0600` on the config file, but you should not
commit the file to version control or sync it to cloud storage. Using SSH keys
or an agent is safer; see the roadmap below.

## Roadmap

tuirsync aims to stay primarily an rsync tool, while borrowing the best parts
of Midnight Commander and ranger-style managers. Planned work includes:

- Keyboard-first operations, rename, and new folder.
- A ranger-like list view with file metadata, filtering, and path jumping.
- Multi-select and cross-pane copy/move between the two panes.
- Safer deletes (trash, size/count preview, stronger root guards).
- Cancellable long-running operations with progress.
- Dry-run diff preview before syncing, and a background transfer queue.
- SSH key/agent support and optional OS keyring instead of plaintext passwords.

See [TODO.md](TODO.md) for the full, prioritized list.

## Contribute

Do you want to lend a hand? That’s great! We accept contributions from everyone, regardless of form.

### Contribute as a community

- The best way to help is **to actually talk about tuirsync** as much as you can in blog posts and articles, or on social media.
- You can answer questions in [the issue tracker](https://github.com/eugeneyng/tuirsync/issues) to help other community members.
- You can financially support development [on Ko-Fi](https://ko-fi.com/eugeneng).

### Contribute as a developer

- Look for issues labelled **Good First Issue** if you want a small, contained task.
- Look for issues labelled **Help Wanted** if you can take on something larger.
- Look for issues labelled **Feature Requests** for design-heavy work; discuss
  the approach in the issue first.
- Run the tests with `pytest` before opening a pull request.

### Donate

You can support the development of tuirsync [on Ko-Fi](https://ko-fi.com/eugeneng). Thanks for your help.

## Acknowledgements

* [![Python][Python]][Python-url]
* [![Textual][Textual]][Textual-url]

## License

[GNU AGPLv3](https://choosealicense.com/licenses/agpl-3.0/)
See `LICENSE` for more information.

<!-- MARKDOWN LINKS & IMAGES -->
[contributors-shield]: https://img.shields.io/github/contributors/eugeneyng/tuirsync.svg
[contributors-url]: https://github.com/eugeneyng/tuirsync/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/eugeneyng/tuirsync/network/members
[forks-url]: https://github.com/eugeneyng/tuirsync/network/members
[stars-shield]: https://img.shields.io/github/stars/eugeneyng/tuirsync/stargazers
[stars-url]: https://github.com/eugeneyng/tuirsync/stargazers
[issues-shield]: https://img.shields.io/github/issues/eugeneyng/tuirsync/issues
[issues-url]: https://github.com/eugeneyng/tuirsync/issues
[project_license]: https://img.shields.io/badge/license-AGPL--3.0-blue.svg
[license-url]: https://github.com/eugeneyng/tuirsync/blob/master/LICENSE
[Python]: https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=fff
[Python-url]: https://www.python.org
[Textual]: https://img.shields.io/badge/Textual-FFFFFF?logo=textual&logoColor=fff
[Textual-url]: https://textual.textualize.io
