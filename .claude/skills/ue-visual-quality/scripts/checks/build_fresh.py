#!/usr/bin/env python3
"""Did the last build really rebuild THIS project's binary? ("Result: Succeeded" alone does not prove it.)

    python build_fresh.py <project_dir> [--since EPOCH]
    python build_fresh.py --selftest

Checks, each printed as one line, then BUILD_FRESH PASS|FAIL:
1. Binaries/<Platform>/*.so|*.dylib|*.dll (and a game executable) newest mtime >= the newest file under Source/
   (.cpp .h .cs .inl). A build that compiled another tree, or broke on someone else's file while a stale log said
   Succeeded, leaves the module older than your edit.
2. --since EPOCH (e.g. `date +%s` taken just before the build): the module must be newer than that moment too.
3. Intermediate/Build/**/Makefile.bin and *.target files must not name another project's folder beside this one
   (a project copied with its Intermediate/ makes UBT build the source project's tree).
   Fix: move the stale makefile aside (`mv Makefile.bin Makefile.bin.stale`) and build again.
"""
import glob, os, re, sys, tempfile, time

SRC_EXT = (".cpp", ".h", ".cs", ".inl", ".hpp")


def newest(paths):
    best = (0.0, "")
    for p in paths:
        try: m = os.path.getmtime(p)
        except OSError: continue
        if m > best[0]: best = (m, p)
    return best


def check(proj, since=None):
    proj = os.path.abspath(proj); name = os.path.basename(proj.rstrip("/")); fails, lines = [], []
    src = [os.path.join(r, f) for r, _, fs in os.walk(os.path.join(proj, "Source")) for f in fs if f.endswith(SRC_EXT)]
    bins = [p for p in glob.glob(os.path.join(proj, "Binaries", "*", "*"))
            if os.path.isfile(p) and (p.lower().endswith((".so", ".dylib", ".dll", ".exe"))
                                      or (os.access(p, os.X_OK) and "." not in os.path.basename(p)))]
    sm, sp = newest(src); bm, bp = newest(bins)
    if not bins: fails.append("no_binary"); lines.append("BINARY none under Binaries/*/")
    else:
        lines.append(f"BINARY {os.path.relpath(bp, proj)} {time.strftime('%m-%d %H:%M:%S', time.localtime(bm))}")
        lines.append(f"SOURCE newest {os.path.relpath(sp, proj) if sp else '-'} {time.strftime('%m-%d %H:%M:%S', time.localtime(sm)) if sm else '-'}")
        if sm > bm + 1: fails.append("binary_older_than_source")
        if since and bm < since: fails.append("binary_older_than_build_start")
    parent = os.path.dirname(proj).replace("\\", "/").rstrip("/")  # sibling projects: <parent>/<other>/
    other = re.compile(re.escape(parent) + r"/([A-Za-z0-9_]+)/", re.I)
    for mf in glob.glob(os.path.join(proj, "Intermediate", "Build", "**", "Makefile.bin"), recursive=True) + \
              glob.glob(os.path.join(proj, "Binaries", "*", "*.target")):
        try: data = open(mf, "rb").read().decode("latin-1").replace("\\", "/")
        except OSError: continue
        names = {m for m in other.findall(data) if m.lower() != name.lower()}
        if names: fails.append("foreign_makefile"); lines.append(f"FOREIGN {os.path.relpath(mf, proj)} names {sorted(names)}")
    for l in lines: print(l)
    print("BUILD_FRESH " + ("PASS" if not fails else "FAIL " + " ".join(sorted(set(fails)))))
    return 0 if not fails else 1


def selftest():
    import io, contextlib
    d = os.path.join(tempfile.mkdtemp(prefix="bf_st_"), "GameB")
    os.makedirs(f"{d}/Source/M"); os.makedirs(f"{d}/Binaries/Linux"); os.makedirs(f"{d}/Intermediate/Build/Linux/E/Development")
    so = f"{d}/Binaries/Linux/libUnrealEditor-M.so"; cpp = f"{d}/Source/M/A.cpp"; mk = f"{d}/Intermediate/Build/Linux/E/Development/Makefile.bin"
    for p in (so, cpp): open(p, "w").write("x")
    par = os.path.dirname(d).replace("\\", "/")
    open(mk, "wb").write(("\x00" + par + "/GameB/Source/M/A.cpp\x00").encode())
    def run(*a):
        with contextlib.redirect_stdout(io.StringIO()) as o: rc = check(d, *a)
        return rc, o.getvalue()
    now = time.time(); os.utime(cpp, (now - 100, now - 100)); os.utime(so, (now - 10, now - 10))
    rc, o = run(); assert rc == 0, o
    os.utime(cpp, (now, now)); rc, o = run(); assert rc == 1 and "binary_older_than_source" in o, o
    os.utime(so, (now + 5, now + 5)); rc, o = run(now + 60); assert rc == 1 and "build_start" in o, o
    open(mk, "wb").write(("\x00" + par + "/GameCore/Source/M/A.cpp\x00").encode()); rc, o = run(); assert rc == 1 and "foreign_makefile" in o, o
    win_game = os.path.join(os.path.dirname(d), "GameWin")
    win_bin = os.path.join(win_game, "Binaries", "Win64")
    os.makedirs(os.path.join(win_bin, "D3D12"))
    with contextlib.redirect_stdout(io.StringIO()) as o:
        assert check(win_game) == 1, o.getvalue()
        assert "no_binary" in o.getvalue(), o.getvalue()
    exe = os.path.join(win_bin, "GameWin-Win64-Shipping.exe")
    with open(exe, "wb") as f: f.write(b"fixture")
    with contextlib.redirect_stdout(io.StringIO()) as o:
        assert check(win_game) == 0, o.getvalue()
        assert os.path.basename(exe) in o.getvalue(), o.getvalue()
    print("build_fresh PASS selftest (fresh and stale builds, copied makefile, runtime directory and Win64 executable checked)")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--selftest" in a: sys.exit(selftest())
    if not a or a[0].startswith("-"): print(__doc__); sys.exit(2)
    since = float(a[a.index("--since") + 1]) if "--since" in a else None
    sys.exit(check(a[0], since))
