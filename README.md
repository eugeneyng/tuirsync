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
- [Contribute](#contribute)
  - [Contribute as a community](#contribute-as-a-community)
  - [Contribute as a developer](#contribute-as-a-developer)
  - [Donate](#donate)
- [Acknowledgements](#acknowledgements)
- [Contact](#contact)
- [License](#license)

## Introduction

tuirsync is a textual-made terminal front-end for rsync transfers.

### Features

- Remote-to-remote transfers, relayed through the local machine (rsync
  supports two remote endpoints in a single invocation).
- Local ↔ remote and local ↔ local transfers using the same interface.
- Two connection panes with a source/destination selector.
- Lazy remote directory browsing over SSH.
- SSH connection profiles (saving and loading), stored in TOML.
- Optional rsync flags: archive, compress, delete, dry-run, excludes,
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

| Key | Action                       |
| --- | ---------------------------- |
| `m` | Open the menu                |
| `s` | Swap the source/destination  |
| `x` | Start a transfer             |
| `r` | Refresh the focused trees    |
| `d` | Toggle dark/light theme      |
| `q` | Quit                         |

In the menu, **New Connection** stores a profile, **Load Connection** assigns
a saved profile to the source or destination pane, and **Change Config
Location** moves where the config file is stored.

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

A profile with an empty `host` represents the local machine.

**Security:** passwords are stored in plaintext. tuirsync enforces mode `0700`
on the config directory and `0600` on the config file, but you should not
commit the file to version control or sync it to cloud storage.

## Contribute

Do you want to lend a hand? That’s great! We accept contributions from everyone, regardless of form.

Here are some of the things you can do to help.

### Contribute as a community

- The best way to help is **to actually talk about tuirsync** as much as you can in blog posts and articles, or on social media.
- You can answer questions in [the issue tracker](https://github.com/eugeneyng/tuirsync/issues) to help other community members.
- You can financially support development [on Ko-Fi](https://ko-fi.com/eugeneng) or by subscribing to [a paid account]() (coming soon).

### Contribute as a developer

- Read our [Contribution Guide]() (planned).
- Look for [issues labelled ‘Bugs’]() if you are looking to have an immediate impact on tuirsync.
- Look for [issues labelled ‘Help Wanted’](). These are issues that you can solve relatively easily.
- Look for [issues labelled ’Good First Issue’](). These issues are for people who want to contribute, but try to work on a small feature first.
- If you are an advanced developer, you can try to tackle [issues labelled ‘Feature Requests’](). These are harder to do and will require a lot of back-and-forth with the repository administrator to make sure we are going to the right direction with the product.

### Donate

You can support the development of tuirsync [on Ko-Fi](https://ko-fi.com/eugeneng). Thanks for your help.

## Acknowledgements

* [![Python][Python]][Python-url]
* [![Textual][Textual]][Textual-url]

## License

[GNU AGPLv3](https://choosealicense.com/licenses/agpl-3.0/)
See `LICENSE` for more information.

## Contact

- [Eugene](https://github.com/eugeneyng)

<!-- MARKDOWN LINKS & IMAGES -->
<!-- https://www.markdownguide.org/basic-syntax/#reference-style-links -->
[contributors-shield]: https://img.shields.io/github/contributors/eugeneyng/tuirsync.svg
[contributors-url]: https://github.com/eugeneyng/tuirsync/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/eugeneyng/tuirsync.svg
[forks-url]: https://github.com/eugeneyng/tuirsync/network/members
[stars-shield]: https://img.shields.io/github/stars/eugeneyng/tuirsync.svg
[stars-url]: https://github.com/eugeneyng/tuirsync/stargazers
[issues-shield]: https://img.shields.io/github/issues/eugeneyng/tuirsync.svg
[issues-url]: https://github.com/eugeneyng/tuirsync/issues
[license-shield]: https://img.shields.io/github/license/eugeneyng/tuirsync.svg
[license-url]: https://github.com/eugeneyng/tuirsync/blob/master/LICENSE
<!-- Shields.io badges. You can a comprehensive list with many more badges at: https://github.com/inttter/md-badges -->
[Alpine]: https://img.shields.io/badge/Alpine.js-8BC0D0?logo=alpinedotjs&logoColor=fff
[Alpine-url]: https://alpinejs.dev/
[Docker]: https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=fff
[Docker-url]: https://docker.com/
[Git]: https://img.shields.io/badge/Git-F05032?logo=git&logoColor=fff
[Git-url]: https://git-scm.com
[Python]: https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=fff
[Python-url]: https://www.python.org
[Textual]: https://img.shields.io/badge/Textual-FFFFFF?logo=textual&logoColor=fff
