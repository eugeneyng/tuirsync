"""The tuirsync Textual application and CLI entry point."""

from __future__ import annotations

import argparse
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Footer, Header

from . import __version__
from .browser import FileTree
from .config import Config, ConfigError, Profile
from .paths import default_config_path, resolve_config_path, save_pointer
from .screens import ConfigLocationScreen, Menu, TransferScreen
from .ssh import Endpoint
from .widgets import Pane


class RSyncApp(App):
    TITLE = "tuirsync"
    SUB_TITLE = f"v{__version__}"
    BINDINGS = [
        ("escape,q", "quit", "Quit"),
        ("d", "dark_toggle", "Toggle Dark Mode"),
        ("m", "menu_toggle", "Menu"),
        ("x", "transfer", "Transfer"),
        ("s", "swap_sides", "Swap Src/Dst"),
        ("r", "refresh_pane", "Refresh"),
    ]

    def __init__(self, config_path: str | None = None) -> None:
        super().__init__()
        self._config_arg = config_path
        self.config: Config | None = None
        self.config_path: Path | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield Pane("source", id="pane-left")
            yield Pane("destination", id="pane-right")
        yield Footer()

    def on_mount(self) -> None:
        resolved = resolve_config_path(self._config_arg)
        if resolved is None:
            self.push_screen(
                ConfigLocationScreen(str(default_config_path())),
                self._on_config_location,
            )
        else:
            self._load_config(resolved)

    # ------------------------------------------------------------------ #
    # config
    # ------------------------------------------------------------------ #

    def _load_config(self, path: Path) -> None:
        try:
            self.config = Config.load(path)
        except ConfigError as exc:
            self.notify(str(exc), severity="error")
            self.config = Config(path=Path(path))
        self.config_path = self.config.path
        self.refresh_panes()

    def _on_config_location(self, result: str | None) -> None:
        if result:
            path = Path(result)
            save_pointer(path)
            self._load_config(path)
            self.notify(f"Config: {path}")
        elif self.config is None:
            self._load_config(default_config_path())

    def open_config_location(self) -> None:
        default = (
            str(self.config_path) if self.config_path else str(default_config_path())
        )
        self.push_screen(ConfigLocationScreen(default), self._on_config_location)

    def refresh_panes(self) -> None:
        for pane in self.query(Pane):
            pane.set_config_path(self.config_path)
            pane.refresh_profiles()

    def add_profile(self, profile: Profile) -> None:
        if self.config is None:
            raise ConfigError("No configuration loaded")
        self.config.add(profile)
        self.refresh_panes()

    def delete_profile(self, name: str) -> None:
        if self.config is None:
            raise ConfigError("No configuration loaded")
        if self.config.get(name) is None:
            return
        self.config.delete(name)
        for pane in self.query(Pane):
            if pane.selected is not None and pane.selected.name == name:
                pane.clear_profile()
        self.refresh_panes()

    def assign_profile(self, role: str, name: str) -> None:
        if self.config is None:
            return
        profile = self.config.get(name)
        if profile is None:
            return
        wanted_source = role == "source"
        for pane in self.query(Pane):
            if pane.is_source != wanted_source:
                continue
            pane.selected = profile
            select = pane.query_one("Select")
            if select.value != name:
                select.value = name
            pane.query_one(FileTree).set_profile(profile)
            break

    # ------------------------------------------------------------------ #
    # actions
    # ------------------------------------------------------------------ #

    def action_dark_toggle(self) -> None:
        self.theme = (
            "textual-dark" if self.theme == "textual-light" else "textual-light"
        )

    def action_menu_toggle(self) -> None:
        self.push_screen(Menu())

    def _source_pane(self) -> Pane | None:
        return next((p for p in self.query(Pane) if p.is_source), None)

    def _destination_pane(self) -> Pane | None:
        return next((p for p in self.query(Pane) if not p.is_source), None)

    def _endpoint(self, pane: Pane | None) -> Endpoint | None:
        if pane is None or pane.selected is None:
            return None
        path = pane.current_path() or pane.selected.path
        return Endpoint(profile=pane.selected, path=path)

    def action_transfer(self) -> None:
        src = self._endpoint(self._source_pane())
        dst = self._endpoint(self._destination_pane())
        if src is None or dst is None:
            self.notify("Select a connection in both panes", severity="warning")
            return
        if src.label == dst.label:
            self.notify("Source and destination are identical", severity="warning")
            return
        self.push_screen(TransferScreen(src, dst))

    def action_swap_sides(self) -> None:
        for pane in self.query(Pane):
            pane.set_side("destination" if pane.is_source else "source")

    def action_refresh_pane(self) -> None:
        for pane in self.query(Pane):
            pane.refresh_tree()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tuirsync", description="Textual TUI front-end for rsync transfers."
    )
    parser.add_argument("--config", help="path to the tuirsync config file")
    parser.add_argument(
        "--version", action="version", version=f"tuirsync {__version__}"
    )
    args = parser.parse_args(argv)
    RSyncApp(config_path=args.config).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())