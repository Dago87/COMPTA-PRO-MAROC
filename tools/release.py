"""Portable source and PyInstaller release builds."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

from app.paths import PROJECT_ROOT


SOURCE_FILES = (
    "app",
    "database/schema.sql",
    "docs",
    "tests",
    "tools",
    "packaging",
    ".github",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "launcher.py",
    "pytest.ini",
    "requirements-dev.txt",
    "requirements.lock",
    "requirements.txt",
)


def _output_directory(value: str | None) -> Path:
    path = Path(value).expanduser() if value else PROJECT_ROOT / "dist"
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def _build_source(output: Path) -> int:
    archive = output / "COMPTA-PRO-MAROC-source.tar.gz"
    checksum = output / f"{archive.name}.sha256"
    temporary_archive = archive.with_suffix(archive.suffix + ".tmp")
    temporary_checksum = checksum.with_suffix(checksum.suffix + ".tmp")
    root_name = "COMPTA-PRO-MAROC"

    with tarfile.open(temporary_archive, "w:gz", format=tarfile.PAX_FORMAT) as package:
        for relative in SOURCE_FILES:
            source = PROJECT_ROOT / relative
            if not source.exists():
                continue
            paths = [source] if source.is_file() else sorted(source.rglob("*"))
            for path in paths:
                if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                    continue
                if ".venv" in path.parts or path.name == ".session_secret" or path.name.startswith(".env"):
                    continue
                if path.suffix in {".sqlite", ".sqlite3", ".db", ".log"} or path.name.endswith(("-wal", "-shm")):
                    continue
                archive_name = (Path(root_name) / path.relative_to(PROJECT_ROOT)).as_posix()
                package.add(path, arcname=archive_name, recursive=False)

    digest = hashlib.sha256(temporary_archive.read_bytes()).hexdigest()
    temporary_checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    temporary_archive.replace(archive)
    temporary_checksum.replace(checksum)
    print(f"Source archive: {archive}")
    print(f"SHA-256: {checksum}")
    return 0


def _build_desktop(output: Path) -> int:
    try:
        import PyInstaller.__main__
    except ImportError as exc:
        raise SystemExit("PyInstaller is missing. Install packaging/build-requirements.txt first.") from exc

    desktop_directory = output / "desktop"
    work_directory = output / "pyinstaller-work"
    desktop_directory.mkdir(parents=True, exist_ok=True)
    work_directory.mkdir(parents=True, exist_ok=True)
    separator = os.pathsep
    arguments = [
        str(PROJECT_ROOT / "launcher.py"),
        "--noconfirm",
        "--clean",
        "--name",
        "COMPTA-PRO-MAROC",
        "--distpath",
        str(desktop_directory),
        "--workpath",
        str(work_directory),
        "--specpath",
        str(work_directory),
        "--windowed",
        "--hidden-import",
        "app.main",
        "--collect-submodules",
        "app",
        "--collect-all",
        "uvicorn",
        "--collect-all",
        "fastapi",
        "--collect-all",
        "starlette",
        "--collect-all",
        "jinja2",
        "--add-data",
        f"{PROJECT_ROOT / 'app' / 'templates'}{separator}app/templates",
        "--add-data",
        f"{PROJECT_ROOT / 'app' / 'static'}{separator}app/static",
        "--add-data",
        f"{PROJECT_ROOT / 'database' / 'schema.sql'}{separator}database",
    ]
    if os.name == "nt":
        arguments.append("--onefile")
    elif sys.platform == "darwin":
        arguments.extend(["--osx-bundle-identifier", "com.comptapromaroc.local"])
        identity = os.environ.get("APPLE_CODESIGN_IDENTITY")
        if identity:
            arguments.extend(["--codesign-identity", identity])
    PyInstaller.__main__.run(arguments)

    if os.name == "nt":
        executable = desktop_directory / "COMPTA-PRO-MAROC.exe"
        _sign_windows_artifact(executable)
        installer_script = PROJECT_ROOT / "packaging" / "windows.iss"
        compiler = shutil.which("ISCC.exe") or shutil.which("ISCC")
        if compiler is None:
            candidates = (
                Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
                Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Inno Setup 6" / "ISCC.exe",
            )
            compiler_path = next((path for path in candidates if path.is_file()), None)
            if compiler_path is None:
                raise SystemExit("Inno Setup 6 was not found. Install it before building the Windows installer.")
            compiler = str(compiler_path)
        version = os.environ.get("COMPTA_VERSION", "0.1.0").removeprefix("v")
        if not re.fullmatch(r"\d+(\.\d+){1,3}", version):
            raise SystemExit(f"COMPTA_VERSION must be a numeric version, got: {version}")
        source_directory = desktop_directory.as_posix()
        subprocess.run(
            [
                compiler,
                f"/DMyAppVersion={version}",
                f'/DMyAppSourceDir="{source_directory}"',
                f"/O{output}",
                str(installer_script),
            ],
            cwd=PROJECT_ROOT,
            check=True,
        )
        installer = output / "COMPTA-PRO-MAROC-Setup.exe"
        _sign_windows_artifact(installer)
        print(f"Windows installer: {installer}")
    elif sys.platform == "darwin":
        print(f"macOS app: {desktop_directory / 'COMPTA-PRO-MAROC.app'}")
    else:
        print(f"Linux executable: {desktop_directory / 'COMPTA-PRO-MAROC'}")
    return 0


def _sign_windows_artifact(path: Path) -> None:
    certificate = os.environ.get("WINDOWS_CERTIFICATE_FILE")
    if not certificate:
        return
    signtool = shutil.which("signtool.exe") or shutil.which("signtool")
    if signtool is None:
        windows_kits = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Windows Kits" / "10" / "bin"
        candidates = sorted(windows_kits.glob("*/x64/signtool.exe"), reverse=True)
        signtool = str(candidates[0]) if candidates else None
    if signtool is None:
        raise SystemExit("A Windows code-signing certificate is set, but SignTool was not found.")
    command = [
        signtool,
        "sign",
        "/fd",
        "SHA256",
        "/tr",
        os.environ.get("WINDOWS_TIMESTAMP_URL", "http://timestamp.digicert.com"),
        "/td",
        "SHA256",
        "/f",
        certificate,
    ]
    password = os.environ.get("WINDOWS_CERTIFICATE_PASSWORD")
    if password:
        command.extend(["/p", password])
    command.append(str(path))
    subprocess.run(command, check=True)
    subprocess.run([signtool, "verify", "/pa", "/v", str(path)], check=True)


def _validate() -> int:
    python = sys.executable
    subprocess.run([python, "-m", "pip", "check"], cwd=PROJECT_ROOT, check=True)
    subprocess.run(
        [python, "-m", "compileall", "-q", "app", "tests", "tools", "launcher.py"],
        cwd=PROJECT_ROOT,
        check=True,
    )
    subprocess.run([python, "-m", "pytest", "-q"], cwd=PROJECT_ROOT, check=True)
    return 0


def run(command: str, output: str | None = None) -> int:
    destination = _output_directory(output)
    if command == "build-source":
        return _build_source(destination)
    if command == "build-desktop":
        return _build_desktop(destination)
    if command == "validate":
        return _validate()
    raise SystemExit(f"Unknown release command: {command}")
