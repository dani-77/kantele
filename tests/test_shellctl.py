"""The Shell tab's logic and, when Qt is available, the tab itself."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kantele import shellctl
from kantele.backends import wasp

try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from kantele.ui import luapage
except ImportError:
    QApplication = None

CONFIG = 'wasp = {}\nwasp.keys = {}\nwasp.bar = { enable = true }\n'


class ConfigStartsAShellTest(unittest.TestCase):
    def check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.lua"
            path.write_text(text)
            return shellctl.config_starts_a_shell(path)

    def test_every_way_of_starting_one(self):
        for line in ('{ "qsd77", "run", "-c", "utumno" },',
                     '{ "sh", "-c", "qsd77 run -c utumno" },',
                     '"qsd77 run -c quickshell-d77",',
                     '{ "qs", "-c", "utumno" },',
                     '{ "fabric-d77" },',
                     '"helium-shell",',
                     '{ "frost", "run" },',
                     '"frost run",',
                     'dofile("/usr/share/quickshell/pmmac/spitfire-pmmac.lua")',
                     '"pmmac run",'):
            self.assertTrue(self.check(line), line)

    def test_pmmac_is_told_apart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.lua"
            path.write_text('dofile("/usr/share/quickshell/pmmac/spitfire-pmmac.lua")\n')
            self.assertTrue(shellctl.config_loads_pmmac(path))
            path.write_text('-- dofile("/usr/share/quickshell/pmmac/spitfire-pmmac.lua")\n'
                            '{ "qsd77", "run", "-c", "utumno" },\n')
            self.assertFalse(shellctl.config_loads_pmmac(path))

    def test_what_is_not_starting_one(self):
        for line in ('-- { "qsd77", "run", "-c", "utumno" },',
                     '{ "dunst" }, -- not fabric-d77',
                     'bind({ "super" }, "t", "spawn", { cmd = { "qsd77", "-c", "utumno", "locker" } })',
                     'bind({ "super" }, "p", "spawn", { cmd = { "fabric-d77-signal", "USR1" } })',
                     'bind({ "super" }, "z", "spawn", { cmd = { "frost", "lock" } })',
                     '{ "swayidle", "-w", "timeout", "300", "kantele-shell lock" },',
                     '"swayidle -w timeout 600 \'pmmac lock\'",',
                     'spitfire.bind("Mod4", "x", function() spitfire.spawn("qsd77 session -c pmmac") end)'):
            self.assertFalse(self.check(line), line)

    def test_a_missing_file(self):
        self.assertFalse(shellctl.config_starts_a_shell(Path("/nonexistent/config.lua")))


class InstallCommandTest(unittest.TestCase):
    def which(self, *found):
        return mock.patch.object(shellctl.shutil, "which",
                                 side_effect=lambda name: name if name in found else None)

    def test_void_also_installs_what_the_templates_leave_out(self):
        with self.which("xbps-install", "pkexec"):
            self.assertEqual(shellctl.install_command("utumno"),
                             ["pkexec", "xbps-install", "-Sy", "quickshell", "qsd77", "utumno"])
            self.assertEqual(shellctl.install_command("helium-d77")[-1], "helium-d77")
            self.assertEqual(shellctl.install_command("frost-d77")[-1], "frost-d77")

    def test_void_without_pkexec(self):
        with self.which("xbps-install"), self.assertRaises(shellctl.CantInstall):
            shellctl.install_command("fabric-d77")

    def test_arch_uses_the_helper_in_a_terminal(self):
        with self.which("pacman", "yay", "alacritty"):
            argv = shellctl.install_command("utumno")
        self.assertEqual(argv[:3], ["alacritty", "-e", "sh"])
        self.assertEqual(argv[-4:], ["yay", "-S", "qsd77", "utumno"])

    def test_quickshell_d77_is_no_longer_offered(self):
        self.assertNotIn("quickshell-d77", shellctl.SHELLS)
        self.assertNotIn("quickshell-d77", shellctl.VOID_PACKAGES)
        self.assertNotIn("quickshell-d77", shellctl.ARCH_PACKAGES)

    def test_arch_prefers_paru_and_foot_needs_no_flag(self):
        with self.which("pacman", "paru", "yay", "foot", "xterm"):
            argv = shellctl.install_command("fabric-d77")
        self.assertEqual(argv[:2], ["foot", "sh"])
        self.assertEqual(argv[-3:], ["paru", "-S", "fabric-d77"])

    def test_arch_without_a_helper_says_what_to_install(self):
        with self.which("pacman"), self.assertRaisesRegex(shellctl.CantInstall, "paru or yay"):
            shellctl.install_command("fabric-d77")

    def test_arch_without_a_terminal_gives_the_command(self):
        with self.which("pacman", "paru"), self.assertRaisesRegex(
                shellctl.CantInstall, "paru -S fabric-d77"):
            shellctl.install_command("fabric-d77")

    def test_another_distro(self):
        with self.which(), self.assertRaises(shellctl.CantInstall):
            shellctl.install_command("fabric-d77")

    def test_every_shell_has_packages_on_both(self):
        # The X11 shells aren't in the AUR yet; the other Wayland shells are on both.
        self.assertEqual(set(shellctl.VOID_PACKAGES), set(shellctl.SHELLS))
        self.assertEqual(set(shellctl.ARCH_PACKAGES), set(shellctl.shells_for("wayland")) - {"hypocrisy"})

    def test_atg_on_void_brings_quickshell_and_qsd77(self):
        with self.which("xbps-install", "pkexec"):
            self.assertEqual(shellctl.install_command("atg"),
                             ["pkexec", "xbps-install", "-Sy", "quickshell", "qsd77", "atg"])

    def test_hypocrisy_on_void(self):
        with self.which("xbps-install", "pkexec"):
            self.assertEqual(shellctl.install_command("hypocrisy"),
                             ["pkexec", "xbps-install", "-Sy", "hypocrisy"])

    def test_x11_shells_on_arch_say_they_are_not_packaged(self):
        for shell in shellctl.shells_for("x11"):
            with self.which("pacman", "paru", "foot"), self.assertRaises(shellctl.CantInstall) as raised:
                shellctl.install_command(shell)
            self.assertIn("isn't packaged for Arch", str(raised.exception))

    def test_every_shell_has_a_backend(self):
        self.assertEqual(set(shellctl.BACKEND), set(shellctl.SHELLS))
        self.assertEqual(list(shellctl.shells_for("x11")), ["atg", "hypocrisy"])
        self.assertNotIn("atg", shellctl.shells_for("wayland"))
        self.assertIn("hypocrisy", shellctl.shells_for("wayland"))

    def test_hypocrisy_needs_0_2_0_on_wayland(self):
        for version, ok in (("hypocrisy 0.1.1\n", False), ("hypocrisy 0.2.0\n", True),
                            ("hypocrisy 0.10.0\n", True), ("hypocrisy 1.0.0\n", True), ("", False)):
            with self.which("hypocrisy"), mock.patch.object(
                    shellctl.subprocess, "run", return_value=mock.Mock(stdout=version)):
                self.assertEqual(shellctl.installed("hypocrisy", "wayland"), ok, version)
                self.assertEqual(shellctl.outdated("hypocrisy", "wayland"), not ok, version)
                self.assertTrue(shellctl.installed("hypocrisy", "x11"))
        with self.which():
            self.assertFalse(shellctl.installed("hypocrisy", "wayland"))
            self.assertFalse(shellctl.outdated("hypocrisy", "wayland"))


@unittest.skipUnless(shutil.which(wasp.LUA), "needs lua5.4")
class ChooseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for patcher in (
            mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.home),
                                         "XDG_CURRENT_DESKTOP": "sway"}),
            mock.patch.object(wasp, "reload_running", return_value="Saved."),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        (self.home / "wasp").mkdir()
        (self.home / "wasp/config.lua").write_text(CONFIG)

    def test_choose_for_the_next_login_and_back(self):
        path = ("bar", "enable")
        shellctl.choose("wasp", "fabric-d77")
        self.assertEqual(shellctl.chosen("wasp"), "fabric-d77")
        settings = wasp.Config().read()
        self.assertTrue(settings.shell_autostart)
        self.assertIs(settings.values[path], False)

        shellctl.choose("wasp", "")
        self.assertEqual(shellctl.chosen("wasp"), "")
        settings = wasp.Config().read()
        self.assertFalse(settings.shell_autostart)
        self.assertIs(settings.values[path], True)

    def test_each_compositor_keeps_its_own(self):
        shellctl.choice_file("spitfire").parent.mkdir(parents=True, exist_ok=True)
        shellctl.choice_file("spitfire").write_text("utumno\n")
        shellctl.choose("wasp", "fabric-d77")
        self.assertEqual(shellctl.chosen("spitfire"), "utumno")
        self.assertEqual(shellctl.chosen("wasp"), "fabric-d77")

    def test_x11_choice_is_kept_apart(self):
        # whiplash has a Wayland and an X11 choice, in separate files, as
        # kantele-shell keeps them.
        x11 = shellctl.choice_file("whiplash", "x11")
        self.assertEqual(x11.name, "shell-whiplash-x11")
        self.assertEqual(shellctl.choice_file("whiplash").name, "shell-whiplash")
        x11.parent.mkdir(parents=True, exist_ok=True)
        x11.write_text("atg\n")
        shellctl.choice_file("whiplash").write_text("utumno\n")
        self.assertEqual(shellctl.chosen("whiplash", "x11"), "atg")
        self.assertEqual(shellctl.chosen("whiplash"), "utumno")

    def test_a_shell_only_counts_on_its_own_backend(self):
        shellctl.choice_file("whiplash").parent.mkdir(parents=True, exist_ok=True)
        shellctl.choice_file("whiplash").write_text("atg\n")
        shellctl.choice_file("whiplash", "x11").write_text("utumno\n")
        self.assertEqual(shellctl.chosen("whiplash"), "")
        self.assertEqual(shellctl.chosen("whiplash", "x11"), "")

    def test_choose_refuses_a_shell_of_the_other_backend(self):
        with self.assertRaises(ValueError):
            shellctl.choose("wasp", "atg")
        with self.assertRaises(ValueError):
            shellctl.choose("wmd77", "utumno", backend="x11")

    def test_lua_compositors_have_no_x11(self):
        from kantele import shellkeys
        with self.assertRaises(shellkeys.LuaError):
            shellkeys.setup("wasp", autostart="on", backend="x11")

    def test_wmd77_bar_makes_room_for_atg_and_comes_back(self):
        import tomllib
        from kantele import shellkeys
        from kantele.backends import pwm
        (self.home / "wmd77").mkdir()
        cfg = self.home / "wmd77/config.toml"
        cfg.write_text("[bar]\nheight = 22\nreserve_top = 30\n")
        with mock.patch.object(pwm, "reload_running", return_value="Saved."):
            shellkeys.setup("wmd77", autostart="on", bar="off", backend="x11")
            bar = tomllib.loads(cfg.read_text())["bar"]
            self.assertEqual((bar["enable"], bar["reserve_top"], bar["height"]), (False, 48, 22))
            # A second switch keeps the first saved values.
            shellkeys.setup("wmd77", bar="off", backend="x11")
            shellkeys.setup("wmd77", autostart="off", bar="default", backend="x11")
        self.assertEqual(tomllib.loads(cfg.read_text())["bar"], {"height": 22, "reserve_top": 30})
        self.assertFalse((self.home / "kantele/wmd77-bar.previous").exists())

    def test_wmd77_is_not_restarted_when_the_bar_is_already_right(self):
        from kantele import shellkeys
        from kantele.backends import pwm
        (self.home / "wmd77").mkdir()
        cfg = self.home / "wmd77/config.toml"
        cfg.write_text("[bar]\nenable = false\n# ATG\nreserve_top = 48\n")
        with mock.patch.object(pwm, "reload_running") as reload:
            shellkeys.setup("wmd77", autostart="on", bar="off", backend="x11")
            shellkeys.setup("wmd77", autostart="off", bar="default", backend="x11")
        reload.assert_not_called()
        self.assertEqual(cfg.read_text(), "[bar]\nenable = false\n# ATG\nreserve_top = 48\n")

    def test_wmd77_falls_back_to_its_own_bar(self):
        import tomllib
        from kantele import shellkeys
        from kantele.backends import pwm
        (self.home / "wmd77").mkdir()
        cfg = self.home / "wmd77/config.toml"
        cfg.write_text("")
        with mock.patch.object(pwm, "reload_running", return_value="Saved."):
            shellkeys.setup("wmd77", bar="off", backend="x11")
            shellkeys.setup("wmd77", bar="on", backend="x11")
        self.assertEqual(tomllib.loads(cfg.read_text())["bar"], {"enable": True})

    def test_wmd77_startup_script_check(self):
        script = self.home / "startup.sh"
        script.write_text("dunst &\nQT_QPA_PLATFORM=xcb qs -n -d -c atg\n")
        self.assertTrue(shellctl.startup_script_starts_a_shell(script))
        # d77void's: kantele-shell start, with ATG as the fallback without Kantele.
        script.write_text("command -v kantele-shell >/dev/null && kantele-shell start ||\n"
                          "\tQT_QPA_PLATFORM=xcb qs -n -d -c atg\n")
        self.assertFalse(shellctl.startup_script_starts_a_shell(script))
        for line in ("hypocrisy &", "exec hypocrisy", "/usr/bin/hypocrisy >/dev/null 2>&1 &",
                     "sh -c 'hypocrisy'", "sh -c hypocrisy", "qsd77 run -c hypocrisy &"):
            script.write_text(line + "\n")
            self.assertTrue(shellctl.startup_script_starts_a_shell(script), line)
        for line in ("hypocrisy launcher toggle", "cat ~/.config/hypocrisy/notes",
                     "qsd77 launcher -c hypocrisy", "qsd77 -c hypocrisy launcher",
                     "qsd77 launcher --config hypocrisy"):
            script.write_text(line + "\n")
            self.assertFalse(shellctl.startup_script_starts_a_shell(script), line)
        script.write_text("# qs -n -d -c atg\ndunst &\n")
        self.assertFalse(shellctl.startup_script_starts_a_shell(script))
        self.assertFalse(shellctl.startup_script_starts_a_shell(self.home / "missing.sh"))

    def test_a_saved_quickshell_d77_choice_means_utumno(self):
        shellctl.choice_file("wasp").parent.mkdir(parents=True, exist_ok=True)
        shellctl.choice_file("wasp").write_text("quickshell-d77\n")
        self.assertEqual(shellctl.chosen("wasp"), "utumno")

    def test_an_unknown_name_in_the_file_counts_as_none(self):
        shellctl.choice_file("wasp").parent.mkdir(parents=True, exist_ok=True)
        shellctl.choice_file("wasp").write_text("noctalia\n")
        self.assertEqual(shellctl.chosen("wasp"), "")

    @unittest.skipIf(QApplication is None, "needs PyQt6")
    def test_tab_outside_the_session(self):
        app = QApplication.instance() or QApplication([])
        (self.home / "wasp/config.lua").write_text(CONFIG + '-- x\nwasp.autostart = { { "fabric-d77" } }\n')
        page = luapage.WaspPage()
        tab = dict(page.parts)["Shell"]
        self.assertFalse(tab.apply_button.isEnabled())
        self.assertFalse(tab.back_button.isEnabled())
        self.assertIn("next login", tab.state.text())
        self.assertIn("config.lua also starts", tab.warning.text())
        self.assertEqual(tab.selected(), "")

        with mock.patch.object(shellctl, "installed", return_value=True):
            tab.combo.setCurrentIndex(tab.combo.findData("utumno"))
        tab.use_next_login()
        self.assertEqual(shellctl.chosen("wasp"), "utumno")
        self.assertEqual(dict(page.parts)["Shell"].selected(), "utumno")
        self.assertTrue(wasp.Config().read().shell_autostart)
        page.deleteLater()
        app.processEvents()

    @unittest.skipIf(QApplication is None, "needs PyQt6")
    def test_a_missing_shell_offers_install_instead_of_apply(self):
        app = QApplication.instance() or QApplication([])
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "wasp",
                                          "XDG_SESSION_TYPE": "wayland"}), \
                mock.patch.object(shellctl, "status", return_value={}), \
                mock.patch.object(shellctl, "installed",
                                  side_effect=lambda name, _backend="": name != "helium-d77"):
            page = luapage.WaspPage()
            page.show()
            tab = dict(page.parts)["Shell"]
            tab.combo.setCurrentIndex(tab.combo.findData("helium-d77"))
            self.assertIn("not installed", tab.combo.currentText())
            self.assertFalse(tab.install_button.isHidden())
            self.assertFalse(tab.apply_button.isEnabled())
            self.assertFalse(tab.next_button.isEnabled())

            tab.combo.setCurrentIndex(tab.combo.findData("utumno"))
            self.assertTrue(tab.install_button.isHidden())
            self.assertTrue(tab.apply_button.isEnabled())
            page.deleteLater()
            app.processEvents()

    @unittest.skipIf(QApplication is None, "needs PyQt6")
    def test_apply_asks_when_config_lua_starts_a_shell(self):
        app = QApplication.instance() or QApplication([])
        (self.home / "wasp/config.lua").write_text(CONFIG + 'wasp.autostart = { { "fabric-d77" } }\n')
        page = luapage.WaspPage()
        tab = dict(page.parts)["Shell"]
        tab.combo.setCurrentIndex(tab.combo.findData("utumno"))
        self.assertIn("config.lua also starts", tab.warning.text())
        with mock.patch.object(luapage.QMessageBox, "warning",
                               return_value=luapage.QMessageBox.StandardButton.No) as asked, \
                mock.patch.object(tab, "run") as run:
            tab.apply_now()
        asked.assert_called_once()
        run.assert_not_called()
        page.deleteLater()
        app.processEvents()

    @unittest.skipIf(QApplication is None, "needs PyQt6")
    def test_saving_the_page_keeps_the_autostart(self):
        app = QApplication.instance() or QApplication([])
        shellctl.choose("wasp", "fabric-d77")
        page = luapage.WaspPage()
        self.assertIsNotNone(page.save(False))
        self.assertTrue(wasp.Config().read().shell_autostart)
        page.deleteLater()
        app.processEvents()


if __name__ == "__main__":
    unittest.main()
