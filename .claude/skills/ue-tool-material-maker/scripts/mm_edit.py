#!/usr/bin/env python3
"""mm_edit.py: list and edit a Material Maker graph (.ptex) without the graph editor.

A .ptex file is JSON: a list of nodes, each with a name, a type and a "parameters" dict; a "graph" node holds its own nodes.
This script prints every node's parameters, and sets numbers, colours and gradients by path, so an agent can recolour an
example to a palette and change its shapes and scale, then export it with the command line.

  python mm_edit.py in.ptex --list                         every node: path, type, parameters (colours as hex)
  python mm_edit.py in.ptex -o out.ptex --set PATH=VALUE [--set ...]

PATH is node[/node...].param, for example  colorize_1.gradient,  Material.albedo_color,  graph_0/bricks_0.columns
VALUE is one of
  a number                              4  or  0.35
  a colour                              #a5784b  (alpha 1)  or  #a5784bff
  a gradient, stops as colour@position  #2b1d14@0,#8a5a3a@0.45,#e0b98a@1
  text (a node's formula, for example)  0.5*$uv.x   (str: forces text where the old value was a number)
Only existing parameters can be set; a wrong path stops with the list of that node's parameters.
"""
import argparse, json, sys


def walk(nodes, prefix=""):
    for n in nodes:
        path = prefix + n.get("name", "?")
        yield path, n
        if isinstance(n.get("nodes"), list):
            yield from walk(n["nodes"], path + "/")


def hexcol(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c[k] * 255))) for k in "rgb") + \
        ("" if abs(c.get("a", 1) - 1) < 1e-6 else "%02x" % round(c["a"] * 255))


def show(v):
    if isinstance(v, dict) and v.get("type") == "Color":
        return hexcol(v)
    if isinstance(v, dict) and v.get("type") == "Gradient":
        return ",".join(f"{hexcol(p)}@{p['pos']:g}" for p in v.get("points", []))
    s = json.dumps(v)
    return s if len(s) <= 70 else s[:67] + "..."


def parse_col(s):
    s = s.strip().lstrip("#")
    if len(s) not in (6, 8):
        raise ValueError("colour must be #rrggbb or #rrggbbaa: " + s)
    v = [int(s[i:i + 2], 16) / 255 for i in range(0, len(s), 2)]
    return dict(r=v[0], g=v[1], b=v[2], a=v[3] if len(v) == 4 else 1.0)


def parse_value(old, s):
    if s.startswith("str:"):
        return s[4:]
    if isinstance(old, str):
        return s
    if isinstance(old, dict) and old.get("type") == "Gradient":
        pts = []
        for stop in s.split(","):
            col, pos = stop.split("@")
            p = parse_col(col)
            p["pos"] = float(pos)
            pts.append(p)
        new = dict(old)
        new["points"] = sorted(pts, key=lambda p: p["pos"])
        return new
    if isinstance(old, dict) and old.get("type") == "Color":
        new = dict(old)
        new.update(parse_col(s))
        return new
    if isinstance(old, bool):
        return s.lower() in ("1", "true", "yes")
    if isinstance(old, int) and not isinstance(old, bool) and "." not in s:
        return int(s)
    return float(s)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ptex")
    ap.add_argument("-o", "--out")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="PATH=VALUE")
    a = ap.parse_args()

    with open(a.ptex, encoding="utf-8") as f:
        g = json.load(f)
    nodes = dict(walk(g.get("nodes", [])))

    if a.list:
        for path, n in nodes.items():
            ps = n.get("parameters") or {}
            print(f"{path}  [{n.get('type')}]")
            for k, v in ps.items():
                print(f"    {k} = {show(v)}")

    for item in a.set:
        path, _, val = item.partition("=")
        node_path, _, param = path.rpartition(".")
        n = nodes.get(node_path)
        if n is None:
            sys.exit(f"no node '{node_path}'. Nodes: {', '.join(nodes)}")
        ps = n.get("parameters") or {}
        if param not in ps:
            sys.exit(f"node '{node_path}' has no parameter '{param}'. It has: {', '.join(ps)}")
        ps[param] = parse_value(ps[param], val)
        print(f"SET {node_path}.{param} = {show(ps[param])}")

    if a.set:
        if not a.out:
            sys.exit("--set needs -o out.ptex (the source example is never overwritten)")
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(g, f, indent="\t")
        print("WROTE", a.out)


if __name__ == "__main__":
    main()
