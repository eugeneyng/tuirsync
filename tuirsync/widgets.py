"""Custom widgets: a connection pane holding a profile selector and file tree."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from textual import work
from textual.app import ComposeResult
from textual.containers import HorizontalGroup, Vertical
from textual.widgets import Button, Label, Select

from .browser import FileTree
from .config import Profile
from .fileops import (
    copy_command,
    delete_command,
    is_protected,
    move_command,
    parent_path,
    paste_destination,
)
from .ssh import SSHError, run_command

LOCAL_ENDPOINT = "__local__"


@dataclass
class Clipboard:
    """A pending copy/move within a single pane."""

    operation: str  # "copy" | "move"
    path: str


class Pane(Vertical):
    """One side of the transfer: a connection selector plus a directory tree."""

    def __init__(self, side: str, id: str | None = None) -> None:
        super().__init__(id=id)
        self.side = side
        self.is_source = side == "source"
        self.selected: Profile | None = None
        self.clipboard: Clipboard | None = None

    def compose(self) -> ComposeResult:
        yield Label(self._title())
        yield Select(
            options=[],
            prompt="Select connection",
            allow_blank=True,
        )
        yield FileTree()
        with HorizontalGroup():
            yield Button("Copy", classes="copy")
            yield Button("Move", classes="move")
            yield Button("Paste", classes="paste")
            yield Button("Delete", variant="error", classes="delete")

    def on_mount(self) -> None:
        self.refresh_profiles()
        self._update_toolbar()

    def _title(self) -> str:
        marker = "SRC" if self.is_source else "DST"
        role = "Source" if self.is_source else "Destination"
        return f"[{marker}] {role}"

    def refresh_profiles(self) -> None:
        config = getattr(self.app, "config", None)
        options: list[tuple[str, str]] = []
        if config is not None:
            options = [(name, name) for name in config.names()]
        options.append(("Local", LOCAL_ENDPOINT))
        select = self.query_one(Select)
        current = select.value if select.value is not Select.NULL else None
        select.set_options(options)
        target = self.selected.name if self.selected else current
        if target is not None and any(value == target for _, value in options):
            select.value = target

    def on_select_changed(self, event: Select.Changed) -> None:
        value = event.value
        if value is Select.NULL:
            return
        config = getattr(self.app, "config", None)
        if value == LOCAL_ENDPOINT:
            self.selected = Profile(name="Local", path=str(Path.home()))
        elif config is not None:
            self.selected = config.get(str(value))
        else:
            self.selected = None
        self.clipboard = None
        self._update_toolbar()
        self.query_one(FileTree).set_profile(self.selected)

    def set_side(self, side: str) -> None:
        self.side = side
        self.is_source = side == "source"
        self.query_one(Label).update(self._title())

    def clear_profile(self) -> None:
        self.selected = None
        self.clipboard = None
        self.query_one(Select).clear()
        self.query_one(FileTree).set_profile(None)
        self._update_toolbar()

    def current_path(self) -> str | None:
        return self.query_one(FileTree).current_path()

    def refresh_tree(self) -> None:
        self.query_one(FileTree).refresh_current()

    def set_config_path(self, config_path) -> None:
        self.query_one(FileTree).set_config_path(config_path)

    # ------------------------------------------------------------------ #
    # file operations
    # ------------------------------------------------------------------ #

    def _update_toolbar(self) -> None:
        self.query_one(".paste", Button).disabled = self.clipboard is None

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button
        if button.has_class("copy"):
            self._mark("copy")
        elif button.has_class("move"):
            self._mark("move")
        elif button.has_class("paste"):
            self._paste()
        elif button.has_class("delete"):
            self._confirm_delete()

    def _mark(self, operation: str) -> None:
        profile = self.selected
        path = self.current_path()
        if profile is None or not path:
            self.notify("Select a connection and an item first", severity="warning")
            return
        if is_protected(path, profile):
            self.notify("Refusing to change the connection root", severity="error")
            return
        self.clipboard = Clipboard(operation=operation, path=path)
        self._update_toolbar()
        self.notify(f"{operation.title()}: {path} — navigate and press Paste")

    def _paste(self) -> None:
        clip = self.clipboard
        profile = self.selected
        if clip is None:
            self.notify("Clipboard is empty", severity="warning")
            return
        if profile is None:
            self.notify("Select a connection first", severity="warning")
            return
        target_dir = self.query_one(FileTree).current_directory()
        if not target_dir:
            self.notify("Open a destination folder first", severity="warning")
            return
        destination = paste_destination(clip.path, target_dir)
        if destination == clip.path:
            self.notify("Source and destination are the same", severity="warning")
            return
        if clip.operation == "copy":
            argv = copy_command(clip.path, destination)
        else:
            argv = move_command(clip.path, destination)
        reloads = [target_dir, parent_path(clip.path)]
        self._execute(
            profile,
            argv,
            f"{clip.operation.title()} complete",
            reloads,
            clear_clipboard=clip.operation == "move",
        )

    def _confirm_delete(self) -> None:
        from .screens import ConfirmScreen

        profile = self.selected
        path = self.current_path()
        if profile is None or not path:
            self.notify("Select a connection and an item first", severity="warning")
            return
        if is_protected(path, profile):
            self.notify("Refusing to delete the connection root", severity="error")
            return
        self.app.push_screen(
            ConfirmScreen(f"Delete {path!r}?"),
            lambda confirmed: self._delete_if(confirmed, path),
        )

    def _delete_if(self, confirmed: bool | None, path: str) -> None:
        if not confirmed or self.selected is None:
            return
        self._execute(
            self.selected,
            delete_command(path),
            "Deleted",
            [parent_path(path)],
        )

    @work(thread=True, exclusive=True)
    def _execute(
        self,
        profile: Profile,
        argv: list[str],
        message: str,
        reloads: list[str],
        clear_clipboard: bool = False,
    ) -> None:
        config_path = getattr(self.app, "config_path", None)
        try:
            code, out, err = run_command(profile, argv, config_path)
        except SSHError as exc:
            self.app.call_from_thread(
                self._op_done, False, str(exc), message, reloads, clear_clipboard
            )
            return
        detail = (err or out).strip()
        self.app.call_from_thread(
            self._op_done, code == 0, detail, message, reloads, clear_clipboard
        )

    def _op_done(
        self,
        ok: bool,
        detail: str,
        message: str,
        reloads: list[str],
        clear_clipboard: bool,
    ) -> None:
        if not self.is_mounted:
            return
        if not ok:
            self.notify(detail or f"{message} failed", severity="error")
            return
        self.notify(message)
        if clear_clipboard:
            self.clipboard = None
            self._update_toolbar()
        tree = self.query_one(FileTree)
        for path in reloads:
            tree.reload_directory(path)
