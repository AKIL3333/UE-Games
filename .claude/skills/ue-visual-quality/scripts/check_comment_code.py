#!/usr/bin/env python3
"""Flag C++ code hidden inside a // comment, before it silently drops a shot, a light setting or a whole case.

    python3 check_comment_code.py [source_dir]        (default: ./Source)      exits 1 if anything is found

A scripted edit that appends `// note` to a line which then gets more code (or joins two lines) turns the rest of that line into
comment text. Real losses: `...; // the face under the trophy Shots.Add(Cl);` dropped a close-up for weeks; a note swallowed a
moon's intensity for five takes; `{ One(...);   // a note }` swallowed a closing brace; a note after an opening brace swallowed a
whole `case` and its `break;`. This flags, in every .cpp and .h under the folder, a comment tail that holds:
  - a statement at its end: a call `Name(...);`, `Obj->Name(...);`, an assignment `Name = ...;`, `break;`, `return ...;`;
  - a member call statement anywhere in it (`->Name(...);`, `::Name(...);`) or any `Name(...);`, `break;`, `continue;`, `return ...;`;
  - a closing brace, on a line whose code opens a block it does not close.
Prose that mentions a call without its semicolon passes. Run it before every build and gate the build on it with `&&`
(never `;`, and never through a pipe, which hides the exit code).
"""
import os, re, sys

STATEMENT = re.compile(r"(?:\b[A-Za-z_]\w*\s*(?:->|\.|::)\s*)*\b[A-Za-z_]\w*\s*\([^;]*\)\s*;\s*$"
                       r"|\b[A-Za-z_][\w.\->\[\]]*\s*(?:=|\+=|-=|\*=|/=)\s*[^;=]+;\s*$"
                       r"|(?:->|::)\s*[A-Za-z_]\w*\s*\([^;]*\)\s*;"
                       r"|\bbreak\s*;\s*$|\breturn\b[^;]*;\s*$")
EXTRA = re.compile(r"\b(?:break|continue)\s*;|\breturn\b[^;]*;|\b[A-Za-z_]\w*\([^()]*\)\s*;")


def comment_tail(line):
    """the text after the first // that is not inside a string or char literal or a /* */ comment, or None"""
    q = None; i = 0
    while i < len(line) - 1:
        c = line[i]
        if q:
            if c == "\\": i += 2; continue
            if c == q: q = None
        elif c in "\"'": q = c
        elif c == "/" and line[i + 1] == "/": return line[i + 2:]
        elif c == "/" and line[i + 1] == "*":
            j = line.find("*/", i + 2)
            if j < 0: return None
            i = j + 2; continue
        i += 1
    return None


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(0)
    src = sys.argv[1] if len(sys.argv) > 1 else "Source"
    if not os.path.isdir(src): raise SystemExit(f"no source folder {src}")
    hits = []
    for d, _, files in os.walk(src):
        for f in files:
            if not f.endswith((".cpp", ".h", ".hpp", ".inl")): continue
            p = os.path.join(d, f)
            for n, line in enumerate(open(p, encoding="utf-8", errors="ignore"), 1):
                body = line.rstrip("\n"); tail = comment_tail(body)
                if tail is None or "http" in tail: continue
                t = tail.rstrip()
                if STATEMENT.search(t) or EXTRA.search(t): hits.append((p, n, tail.strip())); continue
                code = body[:len(body) - len(tail) - 2]
                if t.endswith("}") and code.count("{") > code.count("}"): hits.append((p, n, tail.strip()))
    for p, n, t in hits: print(f"COMMENT_CODE {p}:{n}: ...{t[-120:]}")
    print(f"COMMENT_CODE_CHECK {'CLEAN' if not hits else 'FOUND %d' % len(hits)}")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
