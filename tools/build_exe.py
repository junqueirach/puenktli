"""
Build the Windows app and its release zip.

    python tools/build_exe.py

Needs:  pip install pyinstaller pystray pillow
Output: dist/Puenktli/Puenktli.exe          (the app folder)
        dist/Puenktli-<version>-windows.zip (attach this to the GitHub Release
                                              tagged v<version>; the updater uses it)

The app is built as a folder with its Python modules as separate files
(--onedir, --debug noarchive). A single-file exe, or modules packed inside the
exe, started extremely slowly on PCs whose antivirus re-scans the exe on every
read.
"""

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
NAME = "Puenktli"


def path(*parts):  # absolute, because PyInstaller resolves paths from the spec folder
    return os.path.join(ROOT, *parts)


def main():
    os.chdir(ROOT)
    version = open("VERSION", encoding="utf-8").read().strip()
    sep = os.pathsep  # ';' on Windows
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--windowed", "--debug", "noarchive",
        "--name", NAME, "--icon", path("assets", "puenktli.ico"),
        "--add-data", f"{path('data', 'stops.json')}{sep}data",
        "--add-data", f"{path('VERSION')}{sep}.",
        "--add-data", f"{path('assets', 'puenktli.ico')}{sep}assets",
        "--hidden-import", "pystray._win32",
        "--distpath", "dist", "--workpath", os.path.join("build", "work"),
        "--specpath", "build",
        path("puenktli.pyw"),
    ], check=True)

    app = os.path.join("dist", NAME)
    if not os.path.isfile(os.path.join(app, NAME + ".exe")):
        sys.exit("build failed: exe missing")
    zip_path = os.path.join("dist", f"{NAME}-{version}-windows.zip")
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(app):
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.relpath(full, "dist"))  # keeps the Puenktli/ folder
        z.write(path("LICENSE"), f"{NAME}/LICENSE.txt")
    size = os.path.getsize(zip_path) / 1e6
    print(f"\nbuilt {app}\\{NAME}.exe  and  {zip_path} ({size:.1f} MB), version {version}")


if __name__ == "__main__":
    main()
