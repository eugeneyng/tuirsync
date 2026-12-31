# TODO

Priorities for turning tuirsync from an rsync front-end into a comfortable
terminal file manager that still centers on rsync transfers. Roughly ordered
by value: **Now** (core usability) → **Next** (safety and better transfers) →
**Later** (depth and polish).

## Decisions

- tuirsync stays primarily an rsync tool; MC/ranger-style browsing is a
  first-class companion, not a replacement for transfers.
- A ranger-like list view becomes the default pane view; the tree stays
  available behind a toggle while the list view is evaluated.
- **Sequence:** build the list-view prototype first (item 5), get feedback,
  then layer keyboard actions, rename/mkdir, app-wide clipboard, and
  multi-select on top (items 1–4).
- Default keys (MC-style, avoid clashes with existing `s`/`x`/`r`/`q`):

  | Key | Action |
  | --- | --- |
  | `F1` / `?` | Help overlay |
  | `F2` | Rename |
  | `F5` | Copy |
  | `F6` | Move |
  | `F7` | New folder |
  | `F8` | Delete |
  | `F9` | Menu |
  | `Tab` | Switch pane |
  | `x` | Transfer |
  | `s` | Cycle sort |
  | `.` | Toggle hidden files |
  | `/` | Jump to path |
  | `~` | Home |
  | `Backspace` | Parent directory |
  | `Space` | Mark item |
  | `Ctrl+P` | Command palette |
  | `q` | Quit (when not typing) |

- Rename and mkdir use the existing local/SSH command runner for now; SFTP
  replaces shell file operations later.
- Keyboard-first: every pane action must be a Textual action with a key
  binding, not only a button.

## Now — core file-manager usability

### 1. List-view prototype (do first)

- [ ] **List view with metadata.** Build a `DataTable`-based `FileList` widget
      with Name / Size / Modified / Perms columns; drop Perms then Modified on
      narrow terminals. Show type glyphs (`▸` dir, `@` symlink, `*`
      executable), symlink targets, and a leading `..` entry.
- [ ] **Metadata listing.** Extend `DirEntry` with size, mtime, mode,
      `is_link`, and `link_target`. Local: `os.scandir` + `stat`. Remote:
      single `find -printf` with a plain `ls` fallback.
- [ ] **Navigation and view controls in the list view.** Arrow/`j`/`k`
      movement, `Enter`/`l` open, `Backspace`/`h` up, `.` hidden toggle,
      `s` sort cycle (name/size/mtime, asc/desc), type-ahead filter, path bar
      showing the full current path.
- [ ] **View swap.** Make the list view the default pane view and keep the
      tree behind a toggle (`v`) for comparison; adapt pane operations
      (`current_path`, `current_directory`, reload) to the active view.
- [ ] **Prototype gate.** Run tests and show the layout in action for feedback
      before removing the tree or continuing.

### 2. Keyboard actions (items 1–4, after feedback on the prototype)

- [ ] **Keyboard bindings for pane actions.** Copy, move, paste, delete, and
      refresh should be actions with keys, not just buttons
      (`tuirsync/widgets.py`, `Pane`).
- [ ] **Rename and new folder.** Missing entirely; add `F2` rename and `F7`
      mkdir, working locally and over SSH.
- [ ] **App-level clipboard and cross-pane paste.** Clipboard currently lives
      on each `Pane` and is cleared when the profile changes, so copying from
      source to destination is impossible. Move it to the app, keep source and
      destination panes usable, and add overwrite/skip/rename conflict prompts.
      Reject pasting a directory into itself or a descendant.
- [ ] **Multi-select.** `Space` to mark items, range selection, and operate on
      the whole selection; fall back to the cursor item when none are marked.
- [ ] **Preserve selection across reloads.** `FileTree.reload_directory`
      rebuilds children and loses cursor/expanded state; keep selection by
      path in the list view too.
- [ ] **Help overlay and command palette.** `F1`/`?` for key help, wire up
      Textual's `Ctrl+P` command palette.
- [ ] **Path bar per pane.** Show the full current path, not just the profile
      label at the tree root.

## Next — safety and trustworthy operations

- [ ] **Safer deletes.** Trash instead of `rm -rf` (freedesktop trash locally,
      a trash folder remotely), show item count/size before confirming, and
      protect ancestors of the connection root (`is_protected` only checks the
      root itself).
- [ ] **Cancellable, streaming file operations.** `Pane._execute` uses
      `run_command` with a 60-second timeout, so large copies fail and cannot be
      cancelled. Run like `Transfer` does: process group, raw stream, progress,
      cancel.
- [ ] **Operation/profile race.** `_op_done` reloads paths into whichever
      profile the pane has *now*; capture the profile and pane identity when the
      operation starts.
- [ ] **Config hardening.** Write the config atomically (temp file +
      `os.replace`) with mode `0600` from creation, instead of opening then
      `chmod`.
- [ ] **Fix remote path quoting.** `_remote_spec` doesn't escape spaces or shell
      metacharacters; also pass the ControlMaster `-e` options to rsync so it
      reuses the existing SSH connection.
- [ ] **SSH keys and agent support.** Make passwords optional, support key
      files/passphrases, and optionally store secrets in the OS keyring instead
      of plaintext TOML.
- [ ] **Refresh trees after transfers.** `TransferScreen._finish` calls
      `refresh_panes()`, which only refreshes profiles; views stay stale.

## Next — better transfers (rsync is the point)

- [ ] **Dry-run diff preview.** Run `rsync -n -i` and show additions, changes,
      and deletions before applying.
- [ ] **Transfer queue.** Background jobs, pause/cancel/retry, history, and
      sync selected marked files via `--files-from` rather than only the current
      folder.
- [ ] **Richer options and presets.** Saved flag profiles, excludes from a file,
      `--checksum`, `--update`, `--backup`, `--remove-source-files`, and an
      editable command preview.
- [ ] **Better progress.** Show speed and ETA, and read raw chunks splitting on
      both `\r` and `\n` so `--info=progress2` lines aren't buffered.
- [ ] **Clear cancel semantics.** Escalate SIGTERM → SIGKILL and note that a
      remote rsync may keep running after the local ssh client is killed.
- [ ] **Free-space indicator** for the destination before starting a transfer.

## Later — depth and polish

- [ ] **SFTP backend for browsing and file ops.** Replaces `ls -Ap` and remote
      `cp`/`mv`/`rm` with structured metadata, progress, cancellation, and no
      shell-quoting issues. Keep rsync for transfers.
- [ ] **Architecture cleanup.** Split UI from logic in `Pane`; add a small
      session/operation layer and Textual messages so features above are easier
      to build.
- [ ] **CLI ergonomics.** Startup path arguments (`tuirsync srv:/a ./b`),
      reopen last panes, and skip the first-run config-location dialog by
      defaulting to XDG.
- [ ] **Theme and terminal support.** Respect the terminal's 16-color themes
      and a configurable theme in the config file.
- [ ] **Testing and CI.** End-to-end Textual `Pilot` tests for keyboard flows,
      plus `ruff`/`mypy` and CI.
