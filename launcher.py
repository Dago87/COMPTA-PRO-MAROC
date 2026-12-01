#!/usr/bin/env python3
"""Cross-platform installer and local launcher for COMPTA PRO MAROC."""

from __future__ import annotations

import argparse
import asyncio
import os
import plistlib
import shutil
import socket
import subprocess
import sys
import webbrowser
from pathlib import Path

from app.paths import (
    PROJECT_ROOT,
    application_data_directory,
    restrict_directory_permissions,
    restrict_file_permissions,
)


APP_ID = "com.comptapromaroc.local"
APP_NAME = "COMPTA PRO MAROC"


class InstanceLock:
    """Hold an OS-level lock for the lifetime of the local server process."""

    def __init__(self, path: Path):
        self.path = path
        self.file = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = self.path.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt

                self.file.seek(0, os.SEEK_END)
                if self.file.tell() == 0:
                    self.file.write(b"\0")
                    self.file.flush()
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, OSError):
            self.file.close()
            self.file = None
            return False

        self.file.seek(0)
        self.file.truncate()
        self.file.write(f"{os.getpid()}\n".encode("ascii"))
        self.file.flush()
        return True

    def release(self) -> None:
        if self.file is None:
            return
        if os.name == "nt":
            import msvcrt

            self.file.seek(0)
            try:
                msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            import fcntl

            fcntl.flock(self.file.fileno(), fcntl.LOCK_UN)
        self.file.close()
        self.file = None


def _runtime_python() -> Path:
    if os.name == "nt":
        return PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
    return PROJECT_ROOT / ".venv" / "bin" / "python"


def _ensure_data_directory() -> Path:
    directory = application_data_directory()
    existed = directory.exists()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not existed or not os.environ.get("COMPTA_DATA_DIR"):
        restrict_directory_permissions(directory)
    return directory


def _install(args: argparse.Namespace) -> int:
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or newer is required.")

    python = Path(os.environ.get("PYTHON_BIN", sys.executable)).expanduser()
    if shutil.which(str(python)) is None and not python.is_file():
        raise SystemExit(f"Python interpreter not found: {python}")
    python = Path(shutil.which(str(python)) or python).resolve()
    python_version = subprocess.check_output(
        [str(python), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
        text=True,
    ).strip()
    if tuple(int(part) for part in python_version.split(".")) < (3, 10):
        raise SystemExit(f"Python 3.10 or newer is required; {python} is Python {python_version}.")
    environment = PROJECT_ROOT / ".venv"
    if not _runtime_python().is_file():
        subprocess.run([str(python), "-m", "venv", str(environment)], check=True)

    target_python = _runtime_python()
    venv_version = subprocess.check_output(
        [str(target_python), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
        text=True,
    ).strip()
    if venv_version != python_version:
        raise SystemExit(
            f"The existing .venv uses Python {venv_version}, but {python} is Python {python_version}. "
            "Remove only .venv and run install again to change interpreters."
        )
    requirements = PROJECT_ROOT / "requirements-dev.txt" if args.dev else PROJECT_ROOT / "requirements.lock"
    command = [str(target_python), "-m", "pip", "install"]
    wheelhouse = os.environ.get("COMPTA_WHEELHOUSE")
    if wheelhouse:
        wheelhouse_path = Path(wheelhouse).expanduser()
        if not wheelhouse_path.is_dir():
            raise SystemExit(f"Wheelhouse not found: {wheelhouse_path}")
        command.extend(["--no-index", "--find-links", str(wheelhouse_path)])
    command.extend(["-r", str(requirements)])
    subprocess.run(command, check=True)
    subprocess.run([str(target_python), "-m", "pip", "check"], check=True)
    print(f"Installation complete. Start the app with: {target_python} launcher.py run")
    return 0


def _configure_hidden_console_logging() -> None:
    if sys.stdout is not None and sys.stderr is not None:
        return
    log_directory = application_data_directory() / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / "compta-pro-maroc.log"
    if log_path.is_file() and log_path.stat().st_size > 2 * 1024 * 1024:
        previous = log_path.with_suffix(".log.1")
        previous.unlink(missing_ok=True)
        log_path.replace(previous)
    stream = log_path.open("a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def _configure_output_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def _bind_local_socket(preferred_port: int) -> tuple[socket.socket, int]:
    ports = [preferred_port] if preferred_port == 0 else [preferred_port, *range(preferred_port + 1, min(preferred_port + 101, 65536))]
    ports.append(0)
    last_error: OSError | None = None
    for port in ports:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", port))
            listener.listen(128)
            return listener, int(listener.getsockname()[1])
        except OSError as exc:
            last_error = exc
            listener.close()
    if last_error is not None:
        raise last_error
    raise RuntimeError("No available local port was found.")


async def _serve_with_browser(server, sockets: list[socket.socket], url: str, open_browser: bool) -> None:
    if open_browser:
        async def open_when_ready() -> None:
            while not server.started and not server.should_exit:
                await asyncio.sleep(0.1)
            if server.started:
                webbrowser.open(url, new=1)

        asyncio.create_task(open_when_ready())
    await server.serve(sockets=sockets)


def _run(args: argparse.Namespace) -> int:
    if not getattr(sys, "frozen", False):
        venv_python = _runtime_python()
        if venv_python.is_file() and Path(sys.prefix).resolve() != venv_python.parent.parent.resolve():
            forwarded = ["--no-browser"] if args.no_browser else []
            return subprocess.call([str(venv_python), str(Path(__file__).resolve()), "run", *forwarded, *args.run_args])

    data_directory = _ensure_data_directory()
    _configure_hidden_console_logging()
    _configure_output_encoding()
    instance_lock = InstanceLock(data_directory / ".launcher.lock")
    if not instance_lock.acquire():
        print(f"{APP_NAME} is already running for this user.")
        return 0

    try:
        port_value = os.environ.get("COMPTA_PORT", "8000")
        try:
            preferred_port = int(port_value)
        except ValueError as exc:
            raise SystemExit("COMPTA_PORT must be a number between 0 and 65535.") from exc
        if not 0 <= preferred_port <= 65535:
            raise SystemExit("COMPTA_PORT must be a number between 0 and 65535.")

        listener, port = _bind_local_socket(preferred_port)
        url = f"http://127.0.0.1:{port}"
        print(f"{APP_NAME} is available at {url}", flush=True)

        import uvicorn
        from app.main import app

        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                workers=1,
                log_level=os.environ.get("COMPTA_LOG_LEVEL", "info"),
                access_log=False,
            )
        )
        asyncio.run(_serve_with_browser(server, [listener], url, not args.no_browser))
        return 0
    finally:
        instance_lock.release()


def _autostart_arguments() -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).resolve())]
    return [str(_runtime_python() if _runtime_python().is_file() else Path(sys.executable).resolve()), str(Path(__file__).resolve()), "run"]


def _desktop_exec_argument(argument: str) -> str:
    escaped = argument.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`")
    return f'"{escaped}"'


def _autostart_path() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / f"{APP_ID}.plist"
    if os.name == "nt":
        return Path.home() / ".compta-pro-maroc-autostart"
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    return config_home / "autostart" / f"{APP_ID}.desktop"


def _set_autostart(enable: bool) -> int:
    command = _autostart_arguments()
    if os.name == "nt":
        import winreg

        registry_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
            else:
                try:
                    winreg.DeleteValue(key, APP_NAME)
                except FileNotFoundError:
                    pass
    else:
        path = _autostart_path()
        if not enable:
            path.unlink(missing_ok=True)
        elif sys.platform == "darwin":
            path.parent.mkdir(parents=True, exist_ok=True)
            data_directory = _ensure_data_directory()
            log_directory = data_directory / "logs"
            log_directory_existed = log_directory.exists()
            log_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not log_directory_existed:
                restrict_directory_permissions(log_directory)
            log_path = log_directory / "compta-pro-maroc.log"
            with path.open("wb") as stream:
                plistlib.dump(
                    {
                        "Label": APP_ID,
                        "ProgramArguments": command,
                        "RunAtLoad": True,
                        "KeepAlive": False,
                        "StandardOutPath": str(log_path),
                        "StandardErrorPath": str(log_path),
                    },
                    stream,
                )
            restrict_file_permissions(path)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            if enable:
                path.write_text(
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    f"Name={APP_NAME}\n"
                    f"Exec={' '.join(_desktop_exec_argument(part) for part in command)}\n"
                    "Terminal=false\n"
                    "X-GNOME-Autostart-enabled=true\n",
                    encoding="utf-8",
                )
            else:
                path.unlink(missing_ok=True)

    print(f"Automatic startup {'enabled' if enable else 'disabled'}.")
    return 0


def _autostart(args: argparse.Namespace) -> int:
    if args.action == "status":
        if os.name == "nt":
            import winreg

            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                    winreg.QueryValueEx(key, APP_NAME)
                enabled = True
            except FileNotFoundError:
                enabled = False
        else:
            enabled = _autostart_path().is_file()
        print("enabled" if enabled else "disabled")
        return 0
    return _set_autostart(args.action == "enable")


def _release_command(command: str, output: str | None) -> int:
    from tools import release

    return release.run(command, output)


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0].startswith("-"):
        arguments.insert(0, "run")
    parser = argparse.ArgumentParser(description=APP_NAME)
    commands = parser.add_subparsers(dest="command", required=True)

    install = commands.add_parser("install", help="create a virtual environment and install dependencies")
    install.add_argument("--dev", action="store_true", help="also install test dependencies")

    run = commands.add_parser("run", help="start the local application")
    run.add_argument("--no-browser", action="store_true", help="start without opening a browser")
    run.set_defaults(run_args=[])

    autostart = commands.add_parser("autostart", help="manage user-session automatic startup")
    autostart.add_argument("action", choices=("enable", "disable", "status"))

    for name, help_text in (
        ("validate", "run release validation checks"),
        ("build-source", "create the source archive and SHA-256 file"),
        ("build-desktop", "build the PyInstaller desktop app and Windows installer"),
    ):
        release_parser = commands.add_parser(name, help=help_text)
        release_parser.add_argument("--output", help="optional output directory")

    args, extra = parser.parse_known_args(arguments)
    if args.command == "install":
        return _install(args)
    if args.command == "run":
        args.run_args = extra
        return _run(args)
    if args.command == "autostart":
        return _autostart(args)
    return _release_command(args.command, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
