"""Build a portable desktop archive on the target operating system."""

import argparse
from importlib.metadata import distribution
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import sysconfig
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "AlderReach"
SCHEMAS = ("manifest.json", "save-v1.sql", "save-v2.sql")


def build(output):
    windows = sys.platform == "win32"
    executable = NAME + ".exe" if windows else NAME
    stem = f"{NAME}-{platform.system().lower()}-{platform.machine().lower()}"
    output.mkdir(parents=True, exist_ok=True)
    archive = output / (stem + (".zip" if windows else ".tar.gz"))
    if archive.exists():
        raise FileExistsError(f"Archive already exists: {archive}")

    with TemporaryDirectory(dir=output) as directory:
        temp = Path(directory)
        assets = ROOT / "offline_bootstrap" / "assets"
        command = [
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--name", NAME,
            "--paths", str(ROOT), "--distpath", str(temp / "dist"),
            "--workpath", str(temp / "build"), "--specpath", str(temp),
            "--add-data", f"{assets / 'alder-reach.png'}:offline_bootstrap/assets",
        ]
        for filename in SCHEMAS:
            command.extend(("--add-data", f"{ROOT / 'data' / filename}:data"))
        if windows:
            command.extend(("--windowed", "--icon", str(assets / "alder-reach.ico")))
        command.append(str(ROOT / "tools" / "desktop_entry.py"))
        environment = os.environ.copy()
        environment["PYINSTALLER_CONFIG_DIR"] = str(temp / "cache")
        if sys.platform.startswith("linux"):
            # Standalone CPython distributions can keep Tcl/Tk under their own prefix.
            paths = [str(Path(sys.base_prefix) / "lib")]
            if environment.get("LD_LIBRARY_PATH"):
                paths.append(environment["LD_LIBRARY_PATH"])
            environment["LD_LIBRARY_PATH"] = os.pathsep.join(paths)
        subprocess.run(command, cwd=ROOT, env=environment, check=True)

        app = temp / "dist" / NAME
        shutil.copyfile(ROOT / "LICENSE", app / "LICENSE.txt")
        for location in (Path(sysconfig.get_path("stdlib")), Path(sys.base_prefix)):
            license_file = location / "LICENSE.txt"
            if license_file.is_file():
                shutil.copyfile(license_file, app / "PYTHON-LICENSE.txt")
                break
        for filename in ("TCL-LICENSE.txt", "TK-LICENSE.txt"):
            shutil.copyfile(ROOT / "tools" / "desktop-notices" / filename, app / filename)
        installer = distribution("pyinstaller")
        for notice in installer.files or ():
            if notice.name == "COPYING.txt":
                shutil.copyfile(installer.locate_file(notice), app / "PYINSTALLER-LICENSE.txt")
                break
        (app / "README.txt").write_text(
            f"Alder Reach\n\nExtract this archive, then open {executable}.\n"
            "The game works offline. Profiles and saves are stored in your local application data.\n"
            "Pass --save <path> to use a specific SQLite save. Press F11 to toggle fullscreen.\n",
            encoding="utf-8",
        )
        staged = temp / archive.name
        if windows:
            with ZipFile(staged, "w", ZIP_DEFLATED) as bundle:
                for path in sorted(app.rglob("*")):
                    if path.is_file():
                        bundle.write(path, path.relative_to(app.parent).as_posix())
        else:
            with tarfile.open(staged, "w:gz") as bundle:
                bundle.add(app, arcname=NAME)
        staged.replace(archive)
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    print(build(options.output.resolve()))


if __name__ == "__main__":
    main()
