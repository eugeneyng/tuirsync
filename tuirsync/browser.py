"""Lazy file tree that can browse either the local machine or a remote host."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from textual import work
from textual.widgets import Tree
from textual.widgets.tree import TreeNode

from .config import Profile
from .fileops import parent_path
from .ssh import SSHError, list_directory


@dataclass
class NodeData:
    path: str
    is_dir: bool
    loaded: bool = False


def join_path(base: str, name: str) -> str:
    if base.endswith("/"):
        return base + name
    return base + "/" + name


class FileTree(Tree[NodeData]):
    """A directory tree that lazily lists local or remote directories."""

    def __init__(self, config_path=None, **kwargs) -> None:
        super().__init__("—", **kwargs)
        self._config_path = config_path
        self.profile: Profile | None = None

    def on_mount(self) -> None:
        self.root.data = NodeData(path="", is_dir=True, loaded=False)
        self.root.add_leaf("[dim]Select a connection[/dim]")
        self.root.expand()

    def set_config_path(self, config_path) -> None:
        self._config_path = config_path

    def _resolved_config_path(self):
        return getattr(self.app, "config_path", None) or self._config_path

    def set_profile(self, profile: Profile | None) -> None:
        self.profile = profile
        self.root.remove_children()
        if profile is None:
            self.root.label = "—"
            self.root.add_leaf("[dim]Select a connection[/dim]")
            return

        start = profile.path or "/"
        self.root.label = profile.label()
        self.root.data = NodeData(path=start, is_dir=True, loaded=False)
        self._load(self.root, start)

    def current_path(self) -> str | None:
        node = self.cursor_node
        if node is not None and isinstance(node.data, NodeData):
            return node.data.path
        return None

    def current_directory(self) -> str | None:
        """The directory pastes should target: the cursor dir, else its parent."""
        node = self.cursor_node
        if node is None or not isinstance(node.data, NodeData):
            return None
        if node.data.is_dir:
            return node.data.path
        return parent_path(node.data.path)

    def reload_directory(self, path: str | None) -> None:
        """Re-list a directory node if it is currently loaded/visible."""
        if not path:
            return
        node = self._find(path)
        if node is not None and isinstance(node.data, NodeData) and node.data.is_dir:
            node.data.loaded = False
            self._load(node, node.data.path)

    def _find(self, path: str) -> TreeNode[NodeData] | None:
        stack = [self.root]
        while stack:
            node = stack.pop()
            if isinstance(node.data, NodeData) and node.data.path == path:
                return node
            stack.extend(node.children)
        return None

    def refresh_current(self) -> None:
        node = self.cursor_node
        if node is not None and isinstance(node.data, NodeData) and node.data.is_dir:
            node.data.loaded = False
            self._load(node, node.data.path)

    def on_tree_node_expanded(self, event: Tree.NodeExpanded) -> None:
        node = event.node
        data = node.data
        if isinstance(data, NodeData) and data.is_dir and not data.loaded:
            self._load(node, data.path)

    @work(thread=True, exclusive=False)
    def _load(self, node: TreeNode[NodeData], path: str) -> None:
        profile = self.profile
        if profile is None:
            return
        if isinstance(node.data, NodeData):
            node.data.loaded = True
        try:
            entries = list_directory(profile, path, self._resolved_config_path())
        except SSHError as exc:
            self.app.call_from_thread(self._populate_error, node, str(exc))
            return
        self.app.call_from_thread(self._populate, node, path, entries)

    def _populate(self, node: TreeNode[NodeData], base: str, entries) -> None:
        node.remove_children()
        if not entries:
            node.add_leaf("[dim]empty[/dim]")
            return
        for entry in entries:
            child = join_path(base, entry.name)
            label = entry.name + ("/" if entry.is_dir else "")
            node.add(
                label,
                data=NodeData(path=child, is_dir=entry.is_dir, loaded=False),
                expand=False,
            )
        if not node.is_expanded:
            node.expand()

    def _populate_error(self, node: TreeNode[NodeData], message: str) -> None:
        node.remove_children()
        node.add_leaf(f"[red]{message}[/red]")
        if isinstance(node.data, NodeData):
            node.data.loaded = False