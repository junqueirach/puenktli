"""
Build the app and its release archive for this system.

    python tools/build_exe.py

Windows (Nuitka):
    Needs:  pip install nuitka pystray pillow
            (Nuitka downloads its own C compiler on the first build)
    Output: dist/Puenktli/Puenktli.exe                  the app folder
            dist/Puenktli-<version>-windows.zip         the release zip
            dist/Puenktli-<version>-windows.zip.sha256  its checksum

Linux (PyInstaller):
    Needs:  pip install pyinstaller pystray pillow  (and python3-tk)
    Output: dist/Puenktli/Puenktli
            dist/Puenktli-<version>-linux-x64.tar.gz (+ .sha256)

Releases are normally built by CI (.github/workflows/release.yml) when a
v<version> tag is pushed; the updater needs the archive and its checksum.

Why Nuitka on Windows: antivirus engines flag PyInstaller's loader, which every
PyInstaller exe starts with, whatever the app does. Nuitka compiles the Python
code to C and has no such loader.

Both builds are a folder, never a single file: a single-file exe started
extremely slowly on PCs whose antivirus re-scans the exe on every read. The
bundled data (stops, icons, VERSION) sits in the folder's _internal/, where the
app looks for it, and where the 0.2.0 updater expects it.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
NAME = "Puenktli"
WINDOWS = sys.platform == "win32"
DATA = [("data", "stops.json"), ("VERSION",), ("assets", "puenktli.ico"),
        ("assets", "puenktli.png")]


def path(*parts):  # absolute: PyInstaller resolves paths from the spec folder
    return os.path.join(ROOT, *parts)


def sha256(file):
    h = hashlib.sha256()
    with open(file, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def build_nuitka(version, app):
    nums = ".".join((version.split(".") + ["0"] * 4)[:4])
    out = os.path.join("build", "nuitka")
    subprocess.run([
        sys.executable, "-m", "nuitka", "--standalone", "--assume-yes-for-downloads",
        "--windows-console-mode=disable", "--enable-plugin=tk-inter",
        f"--windows-icon-from-ico={path('assets', 'puenktli.ico')}",
        "--include-module=pystray._win32",
        *[f"--include-data-files={path(*d)}=_internal/{'/'.join(d)}" for d in DATA],
        "--company-name=Luiz Junqueira", "--product-name=Pünktli",
        "--file-description=Pünktli: live Swiss public transport departures",
        f"--file-version={nums}", f"--product-version={nums}",
        "--copyright=MIT License",
        f"--output-dir={out}", f"--output-filename={NAME}.exe",
        path("puenktli.pyw"),
    ], check=True)
    shutil.rmtree(app, ignore_errors=True)
    shutil.copytree(os.path.join(out, "puenktli.dist"), app)


def build_pyinstaller(app):
    sep = os.pathsep
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--windowed", "--debug", "noarchive", "--name", NAME,
        *[f"--add-data={path(*d)}{sep}{os.path.dirname(os.path.join(*d)) or '.'}"
          for d in DATA],
        # the X11 tray backend; AppIndicator would need GTK (gi), which isn't bundled
        "--hidden-import", "pystray._xorg",
        "--distpath", "dist", "--workpath", os.path.join("build", "work"),
        "--specpath", "build",
        path("puenktli.pyw"),
    ], check=True)


def main():
    os.chdir(ROOT)
    version = open("VERSION", encoding="utf-8").read().strip()
    app = os.path.join("dist", NAME)
    exe = os.path.join(app, NAME + (".exe" if WINDOWS else ""))
    if WINDOWS:
        build_nuitka(version, app)
    else:
        build_pyinstaller(app)
    missing = [d for d in DATA if not os.path.isfile(os.path.join(app, "_internal", *d))]
    if not os.path.isfile(exe) or missing:
        sys.exit(f"build failed: {exe} or bundled data {missing} missing")

    if WINDOWS:
        archive = os.path.join("dist", f"{NAME}-{version}-windows.zip")
        if os.path.exists(archive):
            os.remove(archive)
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for root, _, files in os.walk(app):
                for f in files:
                    full = os.path.join(root, f)
                    z.write(full, os.path.relpath(full, "dist"))  # keeps the Puenktli/ folder
            z.write(path("LICENSE"), f"{NAME}/LICENSE.txt")
    else:
        archive = os.path.join("dist", f"{NAME}-{version}-linux-x64.tar.gz")
        shutil.copy(path("LICENSE"), os.path.join(app, "LICENSE.txt"))
        with tarfile.open(archive, "w:gz") as t:  # keeps the execute bit
            t.add(app, arcname=NAME)
    digest = sha256(archive)
    with open(archive + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write(f"{digest}  {os.path.basename(archive)}\n")
    size = os.path.getsize(archive) / 1e6
    print(f"\nbuilt {exe} and {archive} ({size:.1f} MB), version {version}")
    print(f"SHA-256 {digest}  {os.path.basename(archive)}")
    print(f"SHA-256 {sha256(exe)}  {os.path.basename(exe)}")


if __name__ == "__main__":
    main()
