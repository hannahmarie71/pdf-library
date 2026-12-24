"""What differs between a Mac and a Windows computer. Everything else in the program is the same for both."""
import json
import os
import re
import subprocess
import sys
import threading

WINDOWS = sys.platform == "win32"
_reading = threading.Lock()


def quietly(cmd, how=15):
    """The same command, giving way to everything else on the computer."""
    return cmd if WINDOWS else ["/usr/bin/nice", "-n", str(how)] + cmd


if WINDOWS:
    _start = subprocess.Popen.__init__

    def _hidden(self, *a, **k):                              # otherwise a black window flashes up for every PDF that is read
        k["creationflags"] = k.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
        k.setdefault("stdin", subprocess.DEVNULL)           # sharing ours, which is always being listened to, would freeze the new program
        _start(self, *a, **k)
    subprocess.Popen.__init__ = _hidden


def give_way():
    """This whole program runs behind everything else."""
    if WINDOWS:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)      # below normal
    else:
        os.nice(10)


def alive(pid):
    """Is the program that started this one still running?"""
    if not WINDOWS:
        return os.getppid() == pid
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x100000, False, pid)
    if not h:
        return False
    waits = k.WaitForSingleObject(ctypes.c_void_p(h), 0) == 0x102
    k.CloseHandle(ctypes.c_void_p(h))
    return waits


def read_at(f, size, at):
    """`size` bytes from a place in an open file that other threads may be reading too."""
    if hasattr(os, "pread"):
        return os.pread(f.fileno(), size, at)
    with _reading:
        f.seek(at)
        return f.read(size)


def lifeline():
    """What this program listens to, to hear that the one that started it has gone. On Windows it is moved out of the way first:
    a new program is given our standard input too, and would freeze on it for as long as we are listening."""
    if not WINDOWS:
        return sys.stdin.buffer
    import ctypes
    import msvcrt
    own = os.fdopen(os.dup(0), "rb", 0)
    nothing = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nothing, 0)
    os.close(nothing)
    ctypes.windll.kernel32.SetStdHandle(ctypes.c_ulong(0xFFFFFFF6), ctypes.c_void_p(msvcrt.get_osfhandle(0)))
    return own


def curl():
    return os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "curl.exe") if WINDOWS else "/usr/bin/curl"


def show(path, reveal):
    """Show a file in the Finder or Explorer, or open it in the program it belongs to."""
    if WINDOWS:
        if reveal:
            subprocess.Popen('explorer.exe /select,"%s"' % os.path.normpath(path))
        else:
            os.startfile(path)
    else:
        subprocess.Popen(["open", "-R", path] if reveal else ["open", path])


def db_uri(path):
    """A database that is only read, as SQLite wants to be told."""
    p = os.path.abspath(path).replace("\\", "/")
    return "file:%s%s?mode=ro" % ("/" if WINDOWS else "", p.replace("%", "%25").replace("?", "%3f").replace("#", "%23"))


def safe_name(s):
    """A file name that Windows accepts too."""
    if not WINDOWS:
        return s
    s = re.sub(r'\s*:\s*', " - ", s).replace('"', "'")
    s = re.sub(r'[<>|?*\\/\x00-\x1f]', "", s)
    return re.sub(r"\s{2,}", " ", s).strip(" .")

