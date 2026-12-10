"""
Self-update from GitHub for Pünktli.

How a release works: push your changes to the repo's main branch and raise the
number in the VERSION file. Every installed copy compares its own VERSION with
the one on GitHub; "Install" downloads the branch as a zip, checks it, backs up
the current files to .backup/<old version>/ and copies the new files in.
Personal files (config.json, app.log) are never touched.
"""

import io
import json
import os
import re
import shutil
import tempfile
import urllib.request
import zipfile

MAIN_FILE = "puenktli.pyw"
KEEP = {"config.json", "app.log", ".backup", ".git", "__pycache__"}
UA = {"User-Agent": "puenktli-updater"}


def parse_version(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:3]) or (0,)


def local_version(here):
    try:
        with open(os.path.join(here, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def remote_version(repo, branch="main"):
    """VERSION file on GitHub (the repository must be public)."""
    raw = _get(f"https://raw.githubusercontent.com/{repo}/{branch}/VERSION", timeout=15)
    return raw.decode("utf-8").strip()


def install(repo, here, branch="main"):
    """Download, verify and install the branch. Returns the backup folder."""
    data = _get(f"https://github.com/{repo}/archive/refs/heads/{branch}.zip", timeout=120)
    tmp = tempfile.mkdtemp(prefix="puenktli-update-")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for name in z.namelist():  # refuse paths that would escape the folder
                if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
                    raise ValueError(f"unsafe path in update: {name}")
            z.extractall(tmp)
        roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        if len(roots) != 1:
            raise ValueError("unexpected archive layout")
        src = os.path.join(tmp, roots[0])

        # sanity check: the new main file must exist and be valid Python
        main = os.path.join(src, MAIN_FILE)
        if not os.path.isfile(main):
            raise ValueError(f"{MAIN_FILE} missing from the update")
        with open(main, encoding="utf-8") as f:
            compile(f.read(), MAIN_FILE, "exec")

        backup = os.path.join(here, ".backup", local_version(here))
        _copy_tree(here, backup)
        _copy_tree(src, here)
        return backup
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------ the packaged app
# The app is a folder (Puenktli.exe + _internal\ on Windows, Puenktli + _internal/ on
# Linux). It updates from the latest GitHub Release, whose tag is the version (v0.3.0)
# and which holds that folder as Puenktli-<version>-windows.zip and
# Puenktli-<version>-linux-x64.tar.gz, each with its .sha256.
#
#   1. stage_update   download the archive, unpack it next to the app as <app>.new
#   2. the NEW exe is started with  --apply-update <app dir> <old pid>
#   3. apply_update   waits for the old app to exit, moves <app> to <app>.old,
#                     copies the new files to <app> and starts it
#   4. cleanup_update the new app removes <app>.new and <app>.old on its next start
# Any failure in step 3 puts the old folder back and starts it again.

WINDOWS = os.name == "nt"
EXE_NAME = "Puenktli.exe" if WINDOWS else "Puenktli"
# the release archive for this system (0.2.0 and earlier took the first .zip: keep
# the Windows build a .zip, and the only one)
ARCHIVE_SUFFIX = "-windows.zip" if WINDOWS else "-linux-x64.tar.gz"


def latest_release(repo):
    """(version, {"zip": url, "sha256": url, "name": file name}) of the newest
    release's archive for this system. The release must carry <archive>.sha256
    next to it (CI publishes both)."""
    data = json.loads(_get(f"https://api.github.com/repos/{repo}/releases/latest", timeout=15))
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    name = next((n for n in assets if n.lower().endswith(ARCHIVE_SUFFIX)), None)
    if name is None:
        raise ValueError(f"the latest release has no *{ARCHIVE_SUFFIX} for this system")
    if name + ".sha256" not in assets:
        raise ValueError(f"the latest release has no checksum (.sha256) for {name}")
    return data["tag_name"].lstrip("vV"), {"zip": assets[name], "name": name,
                                           "sha256": assets[name + ".sha256"]}


def _unpack(data, name, dest):
    """Unpack a release archive (.zip or .tar.gz) into dest, refusing unsafe paths."""
    def check(member):
        if member.startswith(("/", "\\")) or ".." in member.replace("\\", "/").split("/"):
            raise ValueError(f"unsafe path in update: {member}")
    if name.lower().endswith(".tar.gz"):
        import tarfile
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
            for m in t.getmembers():
                check(m.name)
                if m.issym():  # a link may point up a level, but not out of the archive
                    import posixpath
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(m.name),
                                                               m.linkname))
                    check(target)
                if not (m.isfile() or m.isdir() or m.issym()):
                    raise ValueError(f"unexpected entry in update: {m.name}")
            if hasattr(tarfile, "data_filter"):  # keeps the execute bit, blocks escapes
                t.extractall(dest, filter="data")
            else:
                t.extractall(dest)
    else:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for member in z.namelist():
                check(member)
            z.extractall(dest)


def verify_sha256(data, checksum_file):
    """checksum_file is the text of a .sha256 file: "<hex digest>  <file name>"."""
    import hashlib
    expected = checksum_file.split()[0].lower() if checksum_file.split() else ""
    actual = hashlib.sha256(data).hexdigest()
    if len(expected) != 64 or actual != expected:
        raise ValueError("the download does not match its SHA-256 checksum; nothing was changed")


def _app_root(folder):
    """The folder inside `folder` that holds Puenktli.exe and _internal."""
    for root, dirs, files in os.walk(folder):
        if EXE_NAME in files and "_internal" in dirs:
            return root
    return None


def stage_update(asset, app_dir):
    """Download, verify and unpack the release next to app_dir. Returns the new app's folder."""
    parent = os.path.dirname(os.path.abspath(app_dir))
    if not os.access(parent, os.W_OK):
        raise PermissionError(f"Pünktli can't write to {parent}; move the Pünktli "
                              "folder somewhere of your own (e.g. Documents) and retry")
    data = _get(asset["zip"], timeout=600)
    verify_sha256(data, _get(asset["sha256"], timeout=30).decode("utf-8", "replace"))
    staging = app_dir + ".new"
    shutil.rmtree(staging, ignore_errors=True)
    _unpack(data, asset.get("name") or asset["zip"].rsplit("/", 1)[-1], staging)
    root = _app_root(staging)
    if root is None:
        shutil.rmtree(staging, ignore_errors=True)
        raise ValueError(f"the update does not contain {EXE_NAME} and _internal")
    return root


def _wait_for_exit(pid, seconds=30):
    if not pid:
        return
    if not WINDOWS:
        import time
        for _ in range(int(seconds * 10)):
            try:
                os.kill(int(pid), 0)  # signal 0: only asks whether the process is alive
            except OSError:
                return
            time.sleep(0.1)
        return
    import ctypes
    k32 = ctypes.windll.kernel32
    handle = k32.OpenProcess(0x00100000, False, int(pid))  # SYNCHRONIZE
    if handle:
        k32.WaitForSingleObject(handle, int(seconds * 1000))
        k32.CloseHandle(handle)


def _retry(fn, tries=20):
    """Windows may keep files busy for a moment after a program exits."""
    import time
    for i in range(tries):
        try:
            return fn()
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(0.5)


def launch_app(exe, *args):
    """Start a Pünktli exe as an independent program. PYINSTALLER_RESET_ENVIRONMENT
    stops a PyInstaller parent (0.2.0 on Windows, the Linux build) from passing its
    own runtime folder to the child; the Nuitka build ignores it."""
    import subprocess
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    return subprocess.Popen([exe, *args], cwd=os.path.dirname(exe), env=env)


def apply_update(new_root, app_dir, old_pid, launch=True):
    """Runs inside the NEW exe: swap the app folder and start the new version."""
    _wait_for_exit(old_pid)
    old = app_dir + ".old"
    shutil.rmtree(old, ignore_errors=True)
    try:
        _retry(lambda: os.replace(app_dir, old))
    except OSError:
        if launch:  # nothing was changed: start the current version again
            launch_app(os.path.join(app_dir, EXE_NAME))
        raise
    try:
        shutil.copytree(new_root, app_dir)
    except Exception:
        shutil.rmtree(app_dir, ignore_errors=True)
        _retry(lambda: os.replace(old, app_dir))  # put the working version back
        if launch:
            launch_app(os.path.join(app_dir, EXE_NAME))
        raise
    if launch:
        launch_app(os.path.join(app_dir, EXE_NAME))


def cleanup_update(app_dir):
    for leftover in (app_dir + ".new", app_dir + ".old"):
        shutil.rmtree(leftover, ignore_errors=True)


def _copy_tree(src, dst):
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(src):
        if name in KEEP:
            continue
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isdir(s):
            shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*KEEP))
        else:
            shutil.copy2(s, d)
