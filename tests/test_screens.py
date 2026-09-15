import asyncio

from textual.widgets import Button, ListView

from tuirsync.app import RSyncApp
from tuirsync.browser import FileTree
from tuirsync.config import Config, Profile
from tuirsync.screens import LoadSSHScreen, Menu
from tuirsync.widgets import Clipboard


def _make_app(tmp_path):
    config_path = tmp_path / "config.toml"
    config = Config(config_path)
    config.add(Profile("eunas.local", path=str(tmp_path)))
    config.add(Profile("other", path=str(tmp_path)))
    return RSyncApp(config_path=str(config_path)), config_path


def _local_app(config_path, root):
    config = Config(config_path)
    config.add(Profile("srv", path=str(root)))
    return RSyncApp(config_path=str(config_path))


async def _source_pane(app, pilot):
    app.assign_profile("source", "srv")
    await pilot.pause()
    return next(p for p in app.query("Pane") if p.is_source)


async def _wait_children(pilot, tree, tries=200):
    for _ in range(tries):
        if list(tree.root.children):
            return
        await asyncio.sleep(0.02)


def test_menu_focuses_list_view_on_open(tmp_path):
    app, _ = _make_app(tmp_path)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app.push_screen(Menu())
            await pilot.pause()
            assert isinstance(app.focused, ListView), type(app.focused)

    asyncio.run(run())


def test_load_screen_accepts_dotted_profile_name(tmp_path):
    app, _ = _make_app(tmp_path)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            screen = LoadSSHScreen()
            app.push_screen(screen)
            await pilot.pause()
            items = screen.query_one(ListView).children
            assert "eunas.local" in [item.name for item in items]

    asyncio.run(run())


def test_delete_profile_removes_and_clears_pane(tmp_path):
    app, config_path = _make_app(tmp_path)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app.assign_profile("source", "eunas.local")
            await pilot.pause()
            pane = next(p for p in app.query("Pane") if p.is_source)
            assert pane.selected is not None

            app.delete_profile("eunas.local")
            await pilot.pause()

            assert "eunas.local" not in Config.load(config_path).names()
            assert pane.selected is None

    asyncio.run(run())


def test_menu_closes_on_m(tmp_path):
    app, _ = _make_app(tmp_path)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            app.push_screen(Menu())
            await pilot.pause()
            assert isinstance(app.screen, Menu)
            await pilot.press("m")
            await pilot.pause()
            assert not isinstance(app.screen, Menu)

    asyncio.run(run())


def test_pane_copy_paste_local(tmp_path):
    root = tmp_path / "root"
    (root / "dest").mkdir(parents=True)
    (root / "file.txt").write_text("hi", encoding="utf-8")
    app = _local_app(tmp_path / "config.toml", root)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            pane = await _source_pane(app, pilot)
            tree = pane.query_one(FileTree)
            await _wait_children(pilot, tree)

            assert pane.query_one(".paste", Button).disabled
            dest_node = next(n for n in tree.root.children if n.data and n.data.is_dir)
            tree.select_node(dest_node)
            await pilot.pause()

            pane.clipboard = Clipboard("copy", str(root / "file.txt"))
            pane._update_toolbar()
            assert not pane.query_one(".paste", Button).disabled
            pane._paste()

            target = root / "dest" / "file.txt"
            for _ in range(200):
                if target.exists():
                    break
                await asyncio.sleep(0.02)
            assert target.read_text(encoding="utf-8") == "hi"

    asyncio.run(run())


def test_pane_delete_local(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "f.txt").write_text("x", encoding="utf-8")
    app = _local_app(tmp_path / "config.toml", root)

    async def run():
        async with app.run_test() as pilot:
            await pilot.pause()
            pane = await _source_pane(app, pilot)
            tree = pane.query_one(FileTree)
            await _wait_children(pilot, tree)

            file_node = next(
                n for n in tree.root.children if n.data and not n.data.is_dir
            )
            tree.select_node(file_node)
            await pilot.pause()

            pane._confirm_delete()
            await pilot.pause()
            app.screen.query_one("#yes", Button).press()

            target = root / "f.txt"
            for _ in range(200):
                if not target.exists():
                    break
                await asyncio.sleep(0.02)
            assert not target.exists()

    asyncio.run(run())
