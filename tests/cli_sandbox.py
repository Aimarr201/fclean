"""Entorno aislado para probar la CLI sin modificar la sesión del usuario."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "fclean"


@unittest.skipUnless(sys.platform.startswith("linux"), "requiere Ubuntu y /proc")
class CliSandbox(unittest.TestCase):
    def setUp(self):
        import pwd

        if os.getuid() == 0:
            self.skipTest("fclean se ejecuta como usuario del campus")
        self.addCleanup(os.umask, os.umask(0o077))
        self.home = self.new_directory()
        self.runtime = self.new_directory()
        self.commands = self.new_directory()
        self.script = self.new_directory() / "fclean"
        self.script.write_bytes(SCRIPT.read_bytes())
        try:
            self.user = pwd.getpwuid(os.getuid()).pw_name
        except KeyError:
            # Algunos contenedores asignan un UID sin entrada en la base de usuarios.
            self.user = "fclean-test"
            self.stub("id", 'if [ "$#" -eq 1 ] && [ "$1" = -un ]; then\n'
                      f"    printf '%s\\n' {self.user}\nelse\n    exec /usr/bin/id \"$@\"\nfi")
        self.env = dict(os.environ, HOME=str(self.home), USER=self.user,
                        XDG_RUNTIME_DIR=str(self.runtime), XDG_CONFIG_HOME=str(self.home / ".config"),
                        PATH=str(self.commands) + os.pathsep + os.environ["PATH"])
        for name in ("BASH_ENV", "ENV", "VIRTUAL_ENV", "VSCODE_EXTENSIONS", "ZDOTDIR", "SGO", "XDG_CACHE_HOME",
                     "XDG_DATA_HOME", "UV_CACHE_DIR", "HF_HOME", "FCLEAN_AUTOMATIC", "FCLEAN_LOG_DIR",
                     "FCLEAN_UPDATED_PID", "GIO_LAUNCHED_DESKTOP_FILE", "GIO_LAUNCHED_DESKTOP_FILE_PID"):
            self.env.pop(name, None)
        self.stub("pgrep", "exit 1")
        self.stub("flatpak", "exit 0")
        self.stub("curl", "exit 1")

    def stub(self, name, body):
        command = self.commands / name
        command.write_text(f"#!/bin/sh\n{body}\n")
        command.chmod(0o700)

    def new_directory(self, parent=None):
        temp = tempfile.TemporaryDirectory(dir=parent)
        self.addCleanup(temp.cleanup)
        return Path(temp.name).resolve()

    def mount_sgoinfre(self, *, create_personal=True):
        shm = Path("/dev/shm")
        if not shm.is_dir() or shm.stat().st_dev == self.home.stat().st_dev:
            self.skipTest("requiere /dev/shm en otro sistema de archivos")
        shared = self.new_directory(shm)
        (self.home / "sgoinfre").symlink_to(shared, target_is_directory=True)
        personal = shared / self.user
        if create_personal:
            personal.mkdir()
        return personal

    def run_command(self, *command, cwd=None, check=True, answers=""):
        result = subprocess.run(command, env=self.env, cwd=cwd or self.home,
                                input=answers, capture_output=True, text=True, timeout=30)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def run_cli(self, *options, check=True):
        if options == ("--alias",):
            download = self.put("descarga/fclean", SCRIPT.read_text())
            return self.run_command("bash", download, *options, check=check)
        return self.run_command("bash", self.script, *options, check=check)

    def put(self, relative, content="datos", base=None):
        path = (base or self.home) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path
