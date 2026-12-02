#!/usr/bin/env python3
"""Scans every raw and shipped file for a "do not use for AI training" flag in any form, and for Fab / Epic-marketplace markers.

    python3 check_ai_flags.py [--root .] [--scan RawAssets,Content,Config] [--out Docs/ai_flag_scan.txt]
                              writes the report, exits 1 if a file carries a hard marker

A release that must contain only assets whose licences allow AI training cannot carry any asset with such a flag (all Fab
assets have one), and the people receiving it scan the files themselves, not only the ledgers. Checked here:
  - XMP / IPTC PLUS data-mining fields (plus:DataMining, DMI-PROHIBITED...) in images, audio, models and fonts
  - Adobe Content Credentials / C2PA manifests (JUMBF) and their training-and-mining assertions (c2pa.training-mining,
    c2pa.ai_training, c2pa.ai_generative_training, c2pa.data_mining, cawg.*), "notAllowed" entries
  - TDM reservation (tdm-reservation / TDMRep), "NoAI" / "noimageai" tags, "do not train" wording
  - Fab, Quixel / Megascans, MetaHuman, Mixamo, Adobe Stock, Unreal Marketplace markers (in .uasset files too)
  - licence, readme and saved web-page text that restricts AI or machine-learning use (listed for a human read)
Long markers are searched through whole files; short ones ("noai") only inside metadata blocks and text files, where a
random binary match cannot happen.
Run it on the project folder and again on the unpacked release ZIPs. Keep this script out of anything you ship: its own
rule lists spell out the markers and store names, which another scanner would read as a flag. Pure Python.
"""
import argparse, os, re, sys, json, struct
_ap = argparse.ArgumentParser(description="Scan files for do-not-train flags and store markers")
_ap.add_argument("--root", default="."); _ap.add_argument("--scan", default="RawAssets,Content,Config"); _ap.add_argument("--out", default="Docs/ai_flag_scan.txt")
_A = _ap.parse_args()
ROOT = os.path.abspath(_A.root)
SCAN = [d for d in _A.scan.split(",") if d]
TEXT_EXT = {".txt", ".md", ".json", ".csv", ".html", ".htm", ".xml", ".license", ".lic", ".ini", ".mtlx", ".tres", ".usda", ".rtf"}
LONG = [  # (label, lowercase byte pattern) searched through the whole file
    ("xmp data-mining field", b"datamining"), ("iptc dmi prohibited", b"dmi-prohibited"),
    ("c2pa training/mining assertion", b"training-mining"), ("c2pa ai training assertion", b"ai_training"),
    ("c2pa ai generative training", b"ai_generative_training"), ("c2pa data mining", b"c2pa.data_mining"), ("cawg assertion", b"cawg."),
    ("tdm reservation", b"tdm-reservation"), ("tdmrep", b"tdmrep"), ("do not train", b"do not train"), ("do-not-train", b"do-not-train"),
    ("donottrain", b"donottrain"), ("noimageai", b"noimageai"), ("content credentials", b"contentcredentials"),
    ("fab.com", b"fab.com"), ("fab listing", b"fablisting"), ("fab standard licence", b"fab standard"), ("quixel", b"quixel"), ("megascans", b"megascans"),
    ("metahuman", b"metahuman"), ("mixamo", b"mixamo"), ("adobe stock", b"stock.adobe"), ("adobe stock", b"adobe stock"),
    ("unreal marketplace", b"unrealengine.com/marketplace"), ("ue-only content", b"ue-only"),
]
CASED = [("c2pa manifest label", b"c2pa."), ("c2pa assertion notAllowed", b"notAllowed")]   # case-sensitive (C2PA spells them this way)
SHORT = [("noai tag", re.compile(rb"\bno[\s_-]?ai\b", re.I)), ("ai training wording", re.compile(rb"\b(ai|a\.i\.|artificial intelligence)[\s_-]*(training|train|dataset|data set|model)s?\b", re.I)),
         ("machine learning wording", re.compile(rb"machine[\s_-]learning", re.I)), ("text and data mining wording", re.compile(rb"text[\s_-]and[\s_-]data[\s_-]mining", re.I))]

def meta_blocks(b, ext):
    """The parts of a binary file that hold metadata text: XMP packets, PNG text chunks, RIFF INFO/iXML/XMP, GLB JSON."""
    out = [m.group(0) for m in re.finditer(rb"<x:xmpmeta.{0,200000}?</x:xmpmeta>", b, re.S)]
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        i = 8
        while i + 8 <= len(b):
            n, t = struct.unpack(">I4s", b[i:i + 8])
            if t in (b"tEXt", b"iTXt", b"zTXt", b"caBX", b"eXIf"): out.append(b[i + 8:i + 8 + n])
            if t == b"IEND": break
            i += 12 + n
    if b[:4] == b"RIFF":
        i = 12
        while i + 8 <= len(b):
            t, n = struct.unpack("<4sI", b[i:i + 8])
            if t in (b"LIST", b"iXML", b"_PMX", b"bext", b"axml", b"XMP "): out.append(b[i + 8:i + 8 + n])
            i += 8 + n + (n & 1)
    if b[:4] == b"glTF" and len(b) > 20:
        n = struct.unpack("<I", b[12:16])[0]; out.append(b[20:20 + n])
    if ext == ".gltf": out.append(b)
    if ext == ".tga" and len(b) > 44:
        out.append(b[18:18 + b[0]])                                   # image ID field
        if b[-18:-2] == b"TRUEVISION-XFILE":
            eo, do = struct.unpack("<II", b[-26:-18])
            if eo: out.append(b[eo:eo + 495])                          # extension area (author, comments, software)
            if do: out.append(b[do:-26])                               # developer area
    if b[:2] == b"\xff\xd8":                                          # JPEG: APPn and COM segments (EXIF, XMP, IPTC, JUMBF)
        i = 2
        while i + 4 <= len(b) and b[i] == 0xFF:
            m = b[i + 1]
            if m in (0xD9, 0xDA): break
            n = struct.unpack(">H", b[i + 2:i + 4])[0]
            if 0xE0 <= m <= 0xEF or m == 0xFE: out.append(b[i + 4:i + 2 + n])
            i += 2 + n
    return out
RAWPAYLOAD = {".tga", ".png", ".jpg", ".jpeg", ".wav", ".glb", ".exr", ".bmp", ".tif", ".tiff", ".flac", ".ogg", ".mp3"}

hits = {}; files = 0; bytes_ = 0; c2pa_files = []
def hit(label, rel): hits.setdefault(label, []).append(rel)
for top in SCAN:
    for d, dirs, fs in os.walk(os.path.join(ROOT, top)):
        dirs[:] = [x for x in dirs if x != "__pycache__" and not x.startswith(".venv") and not os.path.exists(os.path.join(d, x, "pyvenv.cfg"))]
        for f in fs:
            p = os.path.join(d, f); rel = os.path.relpath(p, ROOT); ext = os.path.splitext(f)[1].lower()
            try: b = open(p, "rb").read()
            except Exception: continue
            files += 1; bytes_ += len(b); low = b.lower()
            # images, sounds and models: only their metadata can carry a flag (pixel and sample bytes spell words by chance)
            hay = b"\n".join(meta_blocks(b, ext)) if ext in RAWPAYLOAD else b
            hlow = hay.lower()
            for label, pat in LONG:
                if pat in hlow: hit(label, rel)
            for label, pat in CASED:
                if pat in hay: hit(label, rel)
            # nothing from the engine's own content: a cooked reference to an /Engine/ package inside a project asset
            if ext in (".uasset", ".umap"):
                for m in set(re.findall(rb"(?<![A-Za-z0-9_.])/Engine/[A-Za-z0-9_/]{3,80}", b)):   # not /Game/<...>/Engine/ (a project folder)
                    if not m.startswith(b"/Engine/Transient"): hit("engine content reference: " + m.decode()[:70], rel)
            if b"jumb" in b and b"c2pa" in b: c2pa_files.append(rel)
            blocks = [b] if ext in TEXT_EXT else meta_blocks(b, ext)
            for blk in blocks:
                for label, rx in SHORT:
                    m = rx.search(blk)
                    if m: hit(label + ": " + m.group(0).decode("latin-1")[:40], rel)
# a C2PA manifest label inside an image, sound or model is only a flag if a JUMBF box is there too; elsewhere it is chance
real_c2pa = sorted(set(c2pa_files))
hard = ["xmp data-mining field", "iptc dmi prohibited", "c2pa training/mining assertion", "c2pa ai training assertion", "c2pa ai generative training",
        "c2pa data mining", "tdm reservation", "tdmrep", "do not train", "do-not-train", "donottrain", "noimageai", "fab.com", "fab listing",
        "fab standard licence", "quixel", "megascans", "metahuman", "mixamo", "adobe stock", "unreal marketplace", "ue-only content"]
lines = ["# Do-not-train flag scan", "", f"Files scanned: {files} ({bytes_ / 1e9:.2f} GB) under {', '.join(SCAN)}.", "",
         "Checked for: XMP/IPTC data-mining fields, Adobe Content Credentials (C2PA/JUMBF) and their training assertions, TDM reservations,",
         "NoAI tags and do-not-train wording, Fab / Quixel / Megascans / MetaHuman / Mixamo / Adobe Stock / Unreal Marketplace markers,",
         "and licence or page text mentioning AI training or machine learning.", ""]
lines += [f"Files with a C2PA (JUMBF) manifest: {len(real_c2pa)}"] + ["- " + r for r in real_c2pa[:30]] + [""]
for label in sorted(hits):
    fl = sorted(set(hits[label])); lines.append(f"## {label} ({len(fl)} files)"); lines += ["- " + r for r in fl[:40]]; lines.append("")
flagged = sorted(set(r for k, v in hits.items() if k in hard for r in v)) + real_c2pa
lines.append("## Result: " + ("CLEAN - no do-not-train flag or Fab/marketplace marker" if not flagged else f"REVIEW - {len(set(flagged))} files carry a hard marker (read each above)"))
_out = _A.out if os.path.isabs(_A.out) else os.path.join(ROOT, _A.out)
os.makedirs(os.path.dirname(_out), exist_ok=True); open(_out, "w").write("\n".join(lines) + "\n")
print("\n".join(lines[:3] + lines[-1:]))
for k in sorted(hits): print(f"  {k}: {len(set(hits[k]))}")
print("  c2pa manifests:", len(real_c2pa))
sys.exit(1 if flagged else 0)
