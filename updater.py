"""
Self-update from GitHub for Pünktli.

How a release works: push your changes to the repo's main branch and raise the
number in the VERSION file. Every installed copy compares its own VERSION with
the one on GitHub; "Install" downloads the branch as a zip, checks it, backs up
the current files to .backup/<old version>/ and copies the new files in.
Personal files (config.json, app.log) are never touched.
"""

import io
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
