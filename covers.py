"""Small pictures of each PDF's first page, plus page sizes. Made once and kept in the app's data folder.

PDFs are only read. Pictures are made with `pdftoppm`, at most two at a time.
"""
import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

import system
from indexer import EXTRA_PATH

PDFTOPPM = shutil.which("pdftoppm", path=EXTRA_PATH)
PDFINFO = shutil.which("pdfinfo", path=EXTRA_PATH)
SLOTS = threading.Semaphore(2)
last_used = [0.0]                      # when the reader last asked for something: the warm-up waits then
_sizes = {}


def place(folder, path):
    st = os.stat(path)
    name = hashlib.sha1(("%s|%d|%d" % (path, st.st_size, st.st_mtime)).encode("utf-8", "surrogatepass")).hexdigest()
    return os.path.join(folder, "covers", name + ".jpg")


def cover(folder, path, gently=False):
    """Path of the cover picture, or None when this PDF can't give one."""
    try:
        out = place(folder, path)
    except OSError:
        return None
    if not os.path.exists(out):
        with SLOTS:
            if not os.path.exists(out):
                make(path, out, gently)
    return out if os.path.exists(out) and os.path.getsize(out) else None


def make(path, out, gently):
    if not PDFTOPPM:
        return
    os.makedirs(os.path.dirname(out), exist_ok=True)
    part = os.path.join(os.path.dirname(out), "part-" + uuid.uuid4().hex)
    cmd = [PDFTOPPM, "-f", "1", "-l", "1", "-singlefile", "-cropbox", "-scale-to", "340", "-jpeg", "-jpegopt", "quality=82", path, part]
    try:
        subprocess.run(system.quietly(cmd) if gently else cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    except Exception:
        pass
    try:
        if os.path.exists(part + ".jpg"):
            os.replace(part + ".jpg", out)
        else:
            open(out, "wb").close()    # an empty file means: tried, no picture (locked or damaged PDF)
    except OSError:
        pass


def warm(folder, paths):
    """Quietly prepare the covers that don't exist yet, stepping aside while someone is reading."""
    for p in paths:
        while time.time() - last_used[0] < 3:
            time.sleep(1)
        try:
            if not os.path.exists(place(folder, p)):
                cover(folder, p, gently=True)
                time.sleep(0.05)
        except OSError:
            continue


def sizes(path):
    """Page sizes in points as [[width, height, how many pages in a row], …]."""
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime)
    if key in _sizes:
        return _sizes[key]
    out = subprocess.run([PDFINFO, "-f", "1", "-l", "100000", path], stdin=subprocess.DEVNULL, capture_output=True, timeout=20).stdout.replace(b"\r\n", b"\n").decode("utf-8", "replace")
    turned = {int(n): int(r) % 180 for n, r in re.findall(r"^Page\s+(\d+) rot:\s+(-?\d+)", out, re.M)}
    runs = []
    for n, w, h in re.findall(r"^Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+) pts", out, re.M):
        w, h = float(w), float(h)
        if turned.get(int(n)):
            w, h = h, w
        if runs and runs[-1][0] == w and runs[-1][1] == h:
            runs[-1][2] += 1
        else:
            runs.append([w, h, 1])
    if len(_sizes) > 40:
        _sizes.clear()
    _sizes[key] = runs
    return runs
