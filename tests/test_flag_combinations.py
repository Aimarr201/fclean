"""Transiciones entre opciones reales de fclean, con un home nuevo para cada pareja."""

import itertools
import json
import os
import re
import shutil
import stat
import sys
import unittest
from functools import partialmethod

if __package__:
    from .cli_sandbox import CliSandbox, SCRIPT
else:
    from cli_sandbox import CliSandbox, SCRIPT


PUBLIC_FLAGS = (
    "--help", "--dry-run", "--clean", "--fclean", "--keep", "--unkeep", "--kept-list", "--log",
    "--migrate", "--migrate-cache", "--alias", "--install", "--uninstall", "--funinstall",
)
MODES = (*PUBLIC_FLAGS, "--prepare-env")
READ_ONLY = {"--help", "--dry-run", "--kept-list", "--log"}
MOUNT_NEEDED = {"--prepare-env", "--migrate", "--migrate-cache"}


def tree_contents(*roots, logs=()):
    """Compara nombres, contenido, permisos y enlaces sin seguir enlaces fuera del árbol."""
    entries = {}
    for root in roots:
        for path in root.rglob("*"):
            if path in logs:
                continue
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                content = os.readlink(path)
            elif stat.S_ISREG(mode):
                content = path.read_bytes()
            else:
                content = None
            entries[path] = (mode, content)
    return entries


class FlagCombinationTests(CliSandbox):
    def check_pair(self, first, second):
        sequence = (first, second)
        roots = [self.home, self.runtime]
        if MOUNT_NEEDED.intersection(sequence):
            personal = self.mount_sgoinfre()
            roots.append(personal)

        download = self.put("descarga/fclean", SCRIPT.read_text())
        config = self.home / ".config"
        installed = config / "fclean/fclean"
        logs = {download.with_name("fclean.log"), installed.with_name("fclean.log")}
        desktop = config / "autostart/42-fclean.desktop"
        registry = config / "fclean/protected-projects.json"
        zshrc = self.put(".zshrc", "# configuración personal\n")
        project = self.put("mi proyecto/requirements.txt", "").parent
        venv = project / ".venv"
        self.run_command(sys.executable, "-Im", "venv", "--without-pip", venv)
        site = next(venv.glob("lib/python*/site-packages"))
        cache_file = self.put(".cache/temporal")
        extension = self.put(".vscode/extensions/ejemplo/package.json", "{}")

        has_alias = autostart = protected = tracked = False
        has_venv = has_cache_file = True
        for step, mode in enumerate(sequence):
            with self.subTest(step=step + 1, mode=mode):
                compare_tree = mode in READ_ONLY or (step == 1 and first == second)
                before = tree_contents(*roots, logs=logs) if compare_tree else None
                script = installed if installed.exists() else download
                args = [project] if mode in ("--keep", "--unkeep") else []
                result = self.run_command("bash", script, mode, *args, answers="n\n")
                if compare_tree:
                    self.assertEqual(tree_contents(*roots, logs=logs), before)

                if mode == "--install":
                    has_alias = autostart = True
                elif mode == "--alias":
                    has_alias = True
                elif mode == "--uninstall":
                    autostart = False
                elif mode == "--funinstall":
                    has_alias = autostart = protected = tracked = False
                    self.assertFalse(installed.parent.exists())
                    self.assertEqual(list(self.runtime.iterdir()), [])
                elif mode == "--keep":
                    protected = True
                elif mode == "--unkeep":
                    protected = False
                elif mode == "--clean":
                    has_cache_file = False
                    if has_venv and not protected:
                        tracked = True
                elif mode == "--fclean":
                    has_cache_file = False
                    self.assertEqual(result.stderr.count("[y/N]"), int(has_venv and protected))
                    if not protected:
                        has_venv = tracked = False
                elif mode == "--kept-list":
                    self.assertEqual(result.stdout.splitlines(), [repr(str(project))] if protected
                                     else ["No hay proyectos protegidos."])
                elif mode == "--prepare-env":
                    for relative in (".cache/uv", ".cache/huggingface", ".local/share"):
                        self.assertTrue((personal / relative).is_dir())

                self.assertEqual(installed.is_file(), has_alias)
                self.assertEqual(desktop.is_file(), autostart)
                contents = zshrc.read_text()
                self.assertEqual(contents.count("# configuración personal\n"), 1)
                self.assertEqual(contents.count("alias fclean="), int(has_alias))
                self.assertEqual(contents.count("--prepare-env"), int(autostart))
                self.assertLessEqual(len(list(self.home.glob(".zshrc.antes-de-fclean.*"))), 1)
                self.assertEqual(json.loads(registry.read_text()) if registry.exists() else [],
                                 [str(project)] if protected else [])
                self.assertEqual((venv / "bin/python").is_file(), has_venv)
                self.assertEqual((site / "fclean_venv_usage_v1.pth").is_file(), tracked)
                self.assertEqual((site / "_fclean_venv_usage_v1.py").is_file(), tracked)
                self.assertTrue((project / "requirements.txt").is_file())
                self.assertEqual(cache_file.is_file(), has_cache_file)
                self.assertEqual(extension.read_text(), "{}")
                for option, relative in (("--migrate-cache", ".cache"), ("--migrate", ".vscode/extensions")):
                    path = self.home / relative
                    migrated = option in sequence[:step + 1]
                    self.assertEqual(path.is_symlink(), migrated)
                    if migrated:
                        self.assertTrue(path.samefile(personal / relative))

                message = "estrellita en github? 🥺"
                if mode in ("--install", "--clean", "--fclean"):
                    self.assertTrue(result.stdout.endswith(message + "\n"))
                    self.assertEqual(result.stdout.count(message), 1)
                else:
                    self.assertNotIn(message, result.stdout)

    def test_two_flags_in_one_invocation_are_rejected_before_any_changes(self):
        download = self.put("fclean", SCRIPT.read_text())
        flags = (*MODES, "-h")
        for flag in flags:
            self.put(f"{flag}/requirements.txt", "")
        original = tree_contents(self.home, self.runtime)
        for first, second in itertools.product(flags, repeat=2):
            with self.subTest(first=first, second=second):
                result = self.run_command("bash", download, first, second, check=False)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("Uso:", result.stderr)
        self.assertEqual(tree_contents(self.home, self.runtime, logs={download.with_name("fclean.log")}), original)
        self.run_command("bash", download, "--keep", "./--clean")
        self.assertEqual(self.run_cli("--kept-list").stdout.splitlines(), [repr(str(self.home / "--clean"))])

    def test_help_covers_the_public_flags_and_read_only_aliases(self):
        help_text = self.run_cli("--help").stdout
        listed = set(re.findall(r"^  (?:-h, )?(--[\w-]+)", help_text, re.MULTILINE))
        self.assertEqual(listed, set(PUBLIC_FLAGS))
        for args in ((), ("-h",), ("--help",)) * 2:
            self.assertEqual(self.run_cli(*args).stdout, help_text)
        self.assertEqual(tree_contents(self.home, self.runtime), {})

    def test_kept_cache_project_survives_migration_and_both_paths_share_one_entry(self):
        personal = self.mount_sgoinfre()
        project = self.put(".cache/proyecto/requirements.txt", "").parent
        venv = project / ".venv"
        self.run_cli("--keep", project)
        self.run_command(sys.executable, "-Im", "venv", "--without-pip", venv)
        self.run_cli("--migrate-cache")
        moved = personal / ".cache/proyecto"
        self.assertTrue(project.samefile(moved))
        preview = self.run_cli("--dry-run")
        self.assertIn(f"Venv protegido {str(moved / '.venv')!r}", preview.stderr)
        # Una versión anterior pudo registrar las dos rutas después de migrar.
        registry = self.home / ".config/fclean/protected-projects.json"
        registry.write_text(json.dumps([str(project), str(moved)]))
        self.assertEqual(len(self.run_cli("--kept-list").stdout.splitlines()), 1)
        for path in (moved, project):
            self.run_cli("--keep", path)
        self.assertEqual(len(json.loads(registry.read_text())), 1)
        self.run_cli("--clean")
        for _ in range(2):
            result = self.run_command("bash", self.script, "--fclean", answers="n\n")
            self.assertEqual(result.stderr.count("[y/N]"), 1)
            self.assertTrue((venv / "bin/python").is_file())
        self.run_cli("--unkeep", moved)
        result = self.run_cli("--fclean")
        self.assertNotIn("[y/N]", result.stderr)
        self.assertFalse(venv.exists())
        self.assertTrue((self.home / ".cache").is_symlink())

    def test_kept_extension_venv_gets_a_vote_after_extension_migration(self):
        self.mount_sgoinfre()
        key = "ejemplo.editor-1.0.0"
        extensions = self.home / ".vscode/extensions"
        project = self.put(f".vscode/extensions/{key}/pyproject.toml", "").parent
        self.put(f".vscode/extensions/{key}/package.json", json.dumps({
            "publisher": "ejemplo", "name": "editor", "version": "1.0.0"}))
        self.run_command(sys.executable, "-Im", "venv", "--without-pip", project / "env")
        self.run_cli("--keep", project)
        self.run_cli("--migrate")
        (extensions / ".obsolete").write_text(json.dumps({key: True}))
        self.run_cli("--clean")
        self.assertTrue((project / "env/bin/python").exists())
        self.assertEqual(self.run_command("bash", self.script, "--fclean", answers="n\n").stderr.count("[y/N]"), 1)
        result = self.run_command("bash", self.script, "--fclean", answers="y\n")
        self.assertEqual(result.stderr.count("[y/N]"), 1)
        self.assertFalse(project.exists())
        self.assertIn("ruta ausente", self.run_cli("--kept-list").stdout)
        self.run_cli("--unkeep", project)
        self.assertIn("No hay proyectos", self.run_cli("--kept-list").stdout)

    def test_unkeep_can_be_retried_after_move_or_full_uninstall(self):
        project = self.put("viejo/requirements.txt", "").parent
        self.run_cli("--keep", project)
        moved = project.rename(self.home / "nuevo")
        self.run_cli("--keep", moved)
        for _ in range(2):
            self.run_cli("--unkeep", project)
            self.assertEqual(self.run_cli("--kept-list").stdout.splitlines(), [repr(str(moved))])
        self.run_cli("--funinstall")
        for path in (moved, project):
            self.run_cli("--unkeep", path)
        self.assertFalse((self.home / ".config/fclean").exists())

    @unittest.skipUnless(shutil.which("zsh"), "requiere Zsh para probar la sesión actual")
    def test_reinstall_after_full_uninstall_in_one_zsh_session(self):
        source = self.put("descarga/fclean", SCRIPT.read_text())
        rc = self.put("mis dotfiles/.zshrc", "export PERSONAL=conservar\n")
        self.env["ZDOTDIR"] = str(rc.parent)
        project = self.put("proyecto con espacios/pyproject.toml").parent
        self.run_command("zsh", "-fc", """
            for vuelta in 1 2; do
                source "$1" --install || exit 1
                fuente="$XDG_CONFIG_HOME/fclean/fclean"
                source "$fuente" --alias || exit 2
                [[ $PERSONAL == conservar && $+aliases[fclean] == 1 ]] || exit 3
                eval 'fclean --keep "$2"' || exit 4
                eval 'fclean --uninstall' || exit 5
                [[ ! -e "$XDG_CONFIG_HOME/autostart/42-fclean.desktop" ]] || exit 6
                lista=$(eval 'fclean --kept-list') || exit 7
                [[ $lista == *"$2"* ]] || exit 8
                # Un fallo de desinstalación debe permitir reintentar desde el mismo alias.
                touch "$XDG_CONFIG_HOME/fclean/personal"
                if eval 'fclean --funinstall'; then exit 9; fi
                [[ $+aliases[fclean] == 1 ]] || exit 10
                rm "$XDG_CONFIG_HOME/fclean/personal"
                eval 'fclean --funinstall' || exit 11
                [[ $+aliases[fclean] == 0 && ! -e "$fuente" ]] || exit 12
            done
        """, "zsh", source, project)
        self.assertEqual(rc.read_text(), "export PERSONAL=conservar\n")
        self.assertEqual(list(rc.parent.iterdir()), [rc])
        self.assertTrue((project / "pyproject.toml").is_file())

    def test_invalid_arguments_and_sourced_commands_leave_session_and_files_intact(self):
        script = self.put("descarga/fclean", SCRIPT.read_text())
        original = tree_contents(self.home, self.runtime)
        for args in (("",), ("--keep", ""), ("--unkeep", ""),
                     ("--keep", ".", "."), ("--dry-run", "."), ("--list-kept",)):
            with self.subTest(args=args):
                result = self.run_command("bash", script, *args, check=False)
                self.assertEqual(result.returncode, 2)
        if shutil.which("zsh"):
            for flag in set(MODES) - {"--alias", "--install"}:
                with self.subTest(sourced=flag):
                    self.run_command("zsh", "-fc", 'source "$1" "$2"; [[ $? == 2 && $1 == "$3" ]]',
                                     "zsh", script, flag, script)
        self.assertEqual(tree_contents(self.home, self.runtime, logs={script.with_name("fclean.log")}), original)


# unittest identifica cada orden por separado y prepara un entorno aislado para él.
for first, second in itertools.product(MODES, repeat=2):
    name = f"test_{first[2:]}_then_{second[2:]}".replace("-", "_")
    setattr(FlagCombinationTests, name, partialmethod(FlagCombinationTests.check_pair, first, second))
