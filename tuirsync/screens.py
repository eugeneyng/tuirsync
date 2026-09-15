"""Modal screens: config location, menu, new/load connections, transfer."""

from __future__ import annotations

import shlex
from pathlib import Path

from textual import work
from textual.app import ComposeResult
from textual.containers import CenterMiddle, Container, HorizontalGroup
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Log,
    ProgressBar,
    Select,
)

from .config import ConfigError, Profile
from .paths import default_config_path, ensure_private_dir
from .ssh import Endpoint, SSHError, TransferOptions, start_transfer, test_connection

DIALOG_CSS = """
    .dialog {
        width: 70%;
        max-width: 90;
        height: auto;
        max-height: 90%;
        overflow-y: auto;
        border: round $accent;
        padding: 0 2;
    }
    .log { height: 12; }
"""


class ConfigLocationScreen(ModalScreen[str | None]):
    BINDINGS = [("escape", "cancel", "Cancel")]
    CSS = DIALOG_CSS

    def __init__(self, default: str | None = None) -> None:
        super().__init__()
        self._default = default or str(default_config_path())

    def compose(self) -> ComposeResult:
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label("Where should tuirsync store its configuration?")
                yield Label(
                    "[dim]Passwords are stored in plaintext; the file is created "
                    "with mode 600.[/dim]"
                )
                yield Input(value=self._default, id="config-path")
                with HorizontalGroup():
                    yield Button("Save", variant="primary", id="save")
                    yield Button("Cancel", id="cancel")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "save":
            self.dismiss(None)
            return
        raw = self.query_one("#config-path", Input).value.strip()
        if not raw:
            self.notify("Enter a path", severity="error")
            return
        target = Path(raw).expanduser()
        try:
            ensure_private_dir(target.parent)
        except OSError as exc:
            self.notify(f"Cannot use {target}: {exc}", severity="error")
            return
        self.dismiss(str(target))

    def action_cancel(self) -> None:
        self.dismiss(None)


class Menu(ModalScreen[None]):
    BINDINGS = [("escape,q,m", "dismiss", "Close")]
    CSS = DIALOG_CSS

    def compose(self) -> ComposeResult:
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label("Menu")
                yield ListView(
                    ListItem(Label("New Connection"), id="new"),
                    ListItem(Label("Load Connection"), id="load"),
                    ListItem(Label("Transfer"), id="transfer"),
                    ListItem(Label("Change Config Location"), id="config"),
                )
        yield Footer()

    def action_dismiss(self) -> None:
        self.dismiss(None)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item_id = event.item.id
        if item_id == "new":
            self.app.push_screen(NewSSHScreen())
        elif item_id == "load":
            self.app.push_screen(LoadSSHScreen())
        elif item_id == "transfer":
            self.dismiss(None)
            self.app.action_transfer()
        elif item_id == "config":
            self.app.open_config_location()


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancel")]
    CSS = DIALOG_CSS

    def __init__(self, message: str, confirm_label: str = "Delete") -> None:
        super().__init__()
        self._message = message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label(self._message)
                with HorizontalGroup():
                    yield Button("Cancel", id="no")
                    yield Button(self._confirm_label, variant="error", id="yes")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_cancel(self) -> None:
        self.dismiss(False)


class NewSSHScreen(ModalScreen[None]):
    BINDINGS = [("escape,q", "dismiss", "Close")]
    CSS = DIALOG_CSS

    def action_dismiss(self) -> None:
        self.dismiss(None)

    def compose(self) -> ComposeResult:
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label("SSH Connection Settings")
                yield Input(placeholder="name (e.g. server)", id="name")
                yield Input(placeholder="host (e.g. example.com)", id="host")
                yield Input(placeholder="user", id="user")
                yield Input(value="22", placeholder="port", id="port")
                yield Input(placeholder="password", password=True, id="password")
                yield Input(value="/", placeholder="path", id="path")
                with HorizontalGroup():
                    yield Button("Test", id="test")
                    yield Button("Save", variant="primary", id="save")
                    yield Button("Cancel", id="cancel")
        yield Footer()

    def _collect(self) -> Profile | None:
        name = self.query_one("#name", Input).value.strip()
        host = self.query_one("#host", Input).value.strip()
        user = self.query_one("#user", Input).value.strip()
        port_raw = self.query_one("#port", Input).value.strip() or "22"
        password = self.query_one("#password", Input).value
        path = self.query_one("#path", Input).value.strip() or "/"

        if not name:
            self.notify("A profile name is required", severity="error")
            return None
        if not host:
            self.notify("A host is required", severity="error")
            return None
        if not user:
            self.notify("A user is required", severity="error")
            return None
        try:
            port = int(port_raw)
        except ValueError:
            self.notify("Port must be a number", severity="error")
            return None
        return Profile(
            name=name, host=host, user=user, port=port, password=password, path=path
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
            return
        profile = self._collect()
        if profile is None:
            return
        if event.button.id == "test":
            self._test(profile)
            return
        try:
            self.app.add_profile(profile)
        except ConfigError as exc:
            self.notify(str(exc), severity="error")
            return
        self.notify(f"Saved connection {profile.name!r}")
        self.dismiss(None)

    @work(thread=True, exclusive=True)
    def _test(self, profile: Profile) -> None:
        ok, message = test_connection(
            profile, self.app.config_path, profiles=[profile]
        )
        self.app.call_from_thread(
            self.notify, message, severity="information" if ok else "error"
        )


class LoadSSHScreen(ModalScreen[None]):
    BINDINGS = [("escape,q", "dismiss", "Close")]
    CSS = DIALOG_CSS

    def action_dismiss(self) -> None:
        self.dismiss(None)

    def compose(self) -> ComposeResult:
        names = self.app.config.names() if self.app.config else []
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label("Load Saved Connection")
                yield Select(
                    options=[
                        ("Source pane", "source"),
                        ("Destination pane", "destination"),
                    ],
                    value="source",
                    allow_blank=False,
                    id="target",
                )
                if names:
                    yield ListView(
                        *[
                            ListItem(Label(name), name=name)
                            for name in names
                        ]
                    )
                else:
                    yield Label("[dim]No saved connections yet.[/dim]")
                with HorizontalGroup():
                    yield Button("Delete", variant="error", id="delete")
                    yield Button("Cancel", id="cancel")
        yield Footer()

    def _highlighted_name(self) -> str | None:
        item = self.query_one(ListView).highlighted_child
        if item is None:
            return None
        return item.name

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "delete":
            self.dismiss(None)
            return
        name = self._highlighted_name()
        if not name:
            self.notify("Select a connection first", severity="warning")
            return
        self.app.push_screen(
            ConfirmScreen(f"Delete connection {name!r}?"),
            lambda confirmed: self._delete(confirmed, name),
        )

    def _delete(self, confirmed: bool | None, name: str) -> None:
        if confirmed:
            self.app.delete_profile(name)
            self.dismiss(None)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        name = event.item.name
        if not name:
            return
        side = self.query_one("#target", Select).value
        self.app.assign_profile(str(side), name)
        self.dismiss(None)


class TransferScreen(ModalScreen[None]):
    BINDINGS = [("escape", "cancel_or_close", "Close")]
    CSS = DIALOG_CSS

    def __init__(self, src: Endpoint, dst: Endpoint) -> None:
        super().__init__()
        self.src = src
        self.dst = dst
        self._transfer = None

    def compose(self) -> ComposeResult:
        yield Header()
        with CenterMiddle():
            with Container(classes="dialog"):
                yield Label(f"Source:      {self.src.label}")
                yield Label(f"Destination: {self.dst.label}")
                yield Checkbox("Archive (-a)", value=True, id="archive")
                yield Checkbox("Compress (-z)", value=False, id="compress")
                yield Checkbox("Delete extras (--delete)", value=False, id="delete")
                yield Checkbox("Dry run (-n)", value=False, id="dry-run")
                yield Input(
                    placeholder="exclude patterns (comma separated)", id="excludes"
                )
                yield Input(placeholder="bandwidth limit, e.g. 1000 (KB/s)", id="bwlimit")
                yield ProgressBar(total=100, show_percentage=True, id="progress")
                yield Log(classes="log")
                with HorizontalGroup():
                    yield Button("Start", variant="primary", id="start")
                    yield Button("Close", id="close")
        yield Footer()

    def _options(self) -> TransferOptions:
        excludes = [
            part.strip()
            for part in self.query_one("#excludes", Input).value.split(",")
            if part.strip()
        ]
        return TransferOptions(
            archive=self.query_one("#archive", Checkbox).value,
            compress=self.query_one("#compress", Checkbox).value,
            delete=self.query_one("#delete", Checkbox).value,
            dry_run=self.query_one("#dry-run", Checkbox).value,
            excludes=excludes,
            bwlimit=self.query_one("#bwlimit", Input).value.strip(),
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start":
            self.query_one("#start", Button).disabled = True
            self._run(self._options())
        else:
            self.action_cancel_or_close()

    def action_cancel_or_close(self) -> None:
        if self._transfer is not None:
            self._transfer.cancel()
        else:
            self.dismiss(None)

    @work(thread=True, exclusive=True)
    def _run(self, options: TransferOptions) -> None:
        app = self.app
        try:
            transfer = start_transfer(self.src, self.dst, options, app.config_path)
        except SSHError as exc:
            app.call_from_thread(self._finish, False, str(exc))
            return
        self._transfer = transfer
        app.call_from_thread(
            self._log, "$ " + " ".join(shlex.quote(part) for part in transfer.command)
        )
        for line in transfer.lines():
            app.call_from_thread(self._handle_line, line)
        code = transfer.wait()
        self._transfer = None
        app.call_from_thread(
            self._finish, code == 0, f"rsync finished with exit code {code}"
        )

    def _log(self, text: str) -> None:
        if self.is_mounted:
            self.query_one(Log).write_line(text)

    def _handle_line(self, line: str) -> None:
        if not self.is_mounted:
            return
        cleaned = line.rstrip("\n")
        if cleaned:
            self.query_one(Log).write_line(cleaned)
        from .ssh import parse_progress

        value = parse_progress(line)
        if value is not None:
            self.query_one(ProgressBar).update(progress=value)

    def _finish(self, ok: bool, message: str) -> None:
        if not self.is_mounted:
            return
        self.query_one("#start", Button).disabled = False
        self.notify(message, severity="information" if ok else "error")
        if ok:
            self.app.refresh_panes()