"""Makes the app that people can download: with its own Python and PDF tools inside, so nothing else has to be installed.

    bash mac/build.sh
    micromamba create -p /some/env -c conda-forge "python=3.12" poppler
    python3 mac/release.py /some/env            # writes build/release/PDF-Library.zip

Both come from conda-forge, which builds them to be moved to any folder and to run on older versions of macOS.
The PDF tools (Poppler) are separate programs under the GPL; tools/LICENSES says what everything is and where its source is.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

ENV = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "build", "release")
APP = os.path.join(OUT, "PDF Library.app")
TOOLS = os.path.join(APP, "Contents", "Resources", "tools")
PRIVATE = ("words/ugaritic.tsv", "words/often.tsv")          # made from a copyrighted dictionary: never in a download
DROP = ("test", "tkinter", "idlelib", "turtledemo", "ensurepip", "site-packages", "lib2to3", "pydoc_data", "__pycache__", "config-3.12-darwin", "distutils")


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def needs(path):
    """The libraries from the same place that this file loads."""
    out = []
    for line in run("otool", "-L", path).splitlines()[1:]:
        name = line.strip().split(" (")[0]
        if name.startswith(("@rpath/", "@loader_path/")):
            lib = os.path.join(ENV, "lib", os.path.basename(name))
            if os.path.exists(lib):
                out.append(lib)
            else:
                sys.exit("%s needs %s, which isn't there" % (path, name))
        elif not name.startswith(("/usr/lib/", "/System/")):
            sys.exit("%s needs %s from outside" % (path, name))
    return out


shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
shutil.copytree(os.path.join(HERE, "build", "PDF Library.app"), APP, symlinks=True)
for p in PRIVATE:
    p = os.path.join(APP, "Contents", "Resources", "app", p)
    if os.path.exists(p):
        os.remove(p)

os.makedirs(TOOLS + "/bin")
os.makedirs(TOOLS + "/lib")
todo = []
for name in ("pdftotext", "pdftohtml", "pdftoppm", "pdfinfo", "python3.12"):
    shutil.copy2(os.path.join(ENV, "bin", name), TOOLS + "/bin/" + name)
    todo.append(os.path.join(ENV, "bin", name))
os.symlink("python3.12", TOOLS + "/bin/python3")
std = "lib/python3.12"
shutil.copytree(os.path.join(ENV, std), os.path.join(TOOLS, std), ignore=lambda d, names: [n for n in names if n in DROP or n.endswith((".a", ".pyc")) or re.match(r"_(test|xxtest|ctypes_test|tkinter|curses|dbm|gdbm)|readline", n)])
todo += glob.glob(os.path.join(TOOLS, std, "lib-dynload", "*.so"))
used = set()
while todo:
    for lib in needs(todo.pop()):
        real = os.path.realpath(lib)
        if lib not in used:
            used.add(lib)
            shutil.copy2(real, os.path.join(TOOLS, "lib", os.path.basename(lib)))
            todo.append(lib)

with open(TOOLS + "/fonts.conf", "w") as f:
    f.write("""<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>/System/Library/Fonts</dir>
  <dir>/Library/Fonts</dir>
  <dir>~/Library/Fonts</dir>
  <cachedir>~/Library/Caches/PDF Library/fonts</cachedir>
</fontconfig>
""")

# what is inside, its license, and where its source is
lic = TOOLS + "/LICENSES"
os.makedirs(lic)
files = {os.path.basename(p) for p in used} | {os.path.basename(os.path.realpath(p)) for p in used} | {"pdftotext", "python3.12"}
rows = []
for meta in sorted(glob.glob(os.path.join(ENV, "conda-meta", "*.json"))):
    m = json.load(open(meta))
    if not files & {os.path.basename(x) for x in m["files"]}:
        continue
    about = os.path.join(m.get("extracted_package_dir") or m["link"]["source"], "info")
    kept = []
    for d, _, fs in os.walk(os.path.join(about, "licenses")):
        for x in fs:
            os.makedirs(os.path.join(lic, m["name"]), exist_ok=True)
            shutil.copy2(os.path.join(d, x), os.path.join(lic, m["name"], x))
            kept.append(x)
    source = json.load(open(os.path.join(about, "about.json"))).get("home", "") if os.path.exists(os.path.join(about, "about.json")) else ""
    recipe = os.path.join(about, "recipe", "meta.yaml")
    url = re.search(r"^\s*(?:- )?url:\s*(\S+)", open(recipe).read(), re.M) if os.path.exists(recipe) else None
    rows.append("%s %s\n    license: %s\n    home:    %s\n    source:  %s\n    built:   https://github.com/conda-forge/%s-feedstock\n" % (m["name"], m["version"], m.get("license"), source, url[1] if url else "see home", m["name"]))
    if not kept:
        print("no license file for", m["name"], m["version"], m.get("license"))
with open(lic + "/README.txt", "w") as f:
    f.write("Programs and libraries carried in this app, built by conda-forge (https://conda-forge.org) and not changed.\n"
            "Poppler's tools (pdftotext, pdftohtml, pdftoppm, pdfinfo) are separate programs under the GNU GPL; the app only runs them.\n\n" + "\n".join(rows))

inside = [os.path.join(d, x) for d, _, fs in os.walk(TOOLS) for x in fs if not os.path.islink(os.path.join(d, x)) and (x.endswith((".so", ".dylib")) or d.endswith("/bin"))]
for p in inside:
    os.chmod(p, 0o755)
    run("codesign", "--force", "--sign", "-", p)
run("xattr", "-cr", APP)
run("codesign", "--force", "--sign", "-", APP)
run("codesign", "--verify", "--strict", "--deep", APP)
run("ditto", "-c", "-k", "--keepParent", "--norsrc", APP, os.path.join(OUT, "PDF-Library.zip"))
print(len(used), "libraries,", len(rows), "packages; app %d MB, download %d MB" % (int(run("du", "-sm", APP).split()[0]), os.path.getsize(os.path.join(OUT, "PDF-Library.zip")) >> 20))
