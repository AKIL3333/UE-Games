#!/usr/bin/env python3
"""Look card (SKILL.md "Look card"): a seeded draw of rig, time, palette, key, fog, lens and grade that must differ from
each of the last 5 cards in the ledger in at least 3 fields, else it redraws with seed+1. Fixed fields restrict the others
(a dusk rig draws only golden or blue hour), because an unrestricted draw gave "dusk at noon".

    python3 look_card.py <game> <seed> [rig=dusk] [time=..] ... [--board] [--ledger PATH] [--append]

Prints the card as one CSV row (game,seed,rig,time,palette,key,fog,lens,grade); --append adds it to the ledger.
--board: the fixed fields come from the game's board or brief, which decides the look; the card is recorded as
board-fixed and the last-5 rule is skipped (a board is not redrawn to differ from other games).
The rule also stands aside, with a note, when fewer than 3 fields are left to draw (it cannot be met), and it never
compares a game with its own earlier cards. Notes go to stderr; stdout is the card row only.
The ledger: --ledger PATH, else $LOOK_LEDGER, else ue-look-cards.csv in the home folder (one per machine, shared by
every game built there; point $LOOK_LEDGER at a shared file to compare across machines). A missing ledger counts as
empty.
"""
import csv, os, random, sys

FIELDS = {
    "rig": ["low-sun", "dusk", "moonlit night", "practical interior", "neon/station", "cockpit", "iso/diorama", "toon night", "underground"],
    "time": ["dawn", "morning", "noon", "golden hour", "blue hour", "night", "storm light"],
    "palette": ["teal/amber", "violet/lime", "rust/cyan", "rose/slate", "ochre/ultramarine"],
    "key": ["2700", "3500", "4500", "5600", "6500", "8000"],
    "fog": ["clear", "light haze", "mid", "thick"],
    "lens": ["wide 18-24", "normal 35-50", "long 85-135", "mixed"],
    "grade": ["neutral", "warm lift", "cool split-tone", "bleach bypass", "high-contrast filmic", "pastel"],
}
COMPAT = {("rig", "dusk"): {"time": ["golden hour", "blue hour"], "key": ["2700", "3500", "4500"]},
          ("rig", "moonlit night"): {"time": ["night", "blue hour"], "key": ["6500", "8000"]},
          ("rig", "low-sun"): {"time": ["dawn", "morning", "golden hour"], "key": ["3500", "4500", "5600"]},
          ("rig", "neon/station"): {"time": ["night", "blue hour", "storm light"]}}
# Neon and night looks (SKILL.md): a pastel or bleach-bypass grade turned a neon street grey. Enforced by rejecting a
# draw (valid()), not by narrowing the draw, so every card that already obeyed the rules keeps its seed.
NIGHT_GRADES = ["neutral", "high-contrast filmic", "cool split-tone"]
RULES = {("rig", "neon/station"): {"grade": NIGHT_GRADES}, ("rig", "moonlit night"): {"grade": NIGHT_GRADES}}


def valid(c, fixed):
    """The rig's restrictions hold for every field the brief did not fix (a drawn rig obeys them as a fixed one does)."""
    for (k, v), allowed in list(COMPAT.items()) + list(RULES.items()):
        if c.get(k) == v:
            for f, opts in allowed.items():
                if f not in fixed and c[f] not in opts: return False
    return True
COLS = ["game", "seed", *FIELDS]


def draw(seed, fixed):
    r = random.Random(seed); opts = dict(FIELDS)
    for k, v in fixed.items(): opts.update(COMPAT.get((k, v), {}))
    return {k: fixed.get(k) or r.choice(opts[k]) for k in FIELDS}


def pick(seed, fixed, last, tries=5000, quiet=False):
    """The first seed from <seed> whose card differs from each of <last> in >= 3 fields. When no draw can (too few free
    fields, or a run of near cards), stops after <tries> and returns the draw that differs most, so it never hangs."""
    best = None
    for s in range(seed, seed + tries):
        c = draw(s, fixed)
        if not valid(c, fixed): continue      # e.g. a drawn dusk rig at noon, a neon street in pastel
        diff = min((sum(c[k] != r.get(k) for k in FIELDS) for r in last), default=len(FIELDS))
        if diff >= 3: return s, c
        if best is None or diff > best[0]: best = (diff, s, c)
    if best is None: return seed, draw(seed, fixed)
    quiet or note("no draw differs from the last %d cards in 3 fields after %d seeds: kept seed %d (differs in %d)" % (
        len(last), tries, best[1], best[0]))
    return best[1], best[2]


def note(msg):
    print("LOOK_CARD " + msg, file=sys.stderr)


def main(a):
    ledger = a[a.index("--ledger") + 1] if "--ledger" in a else \
        os.environ.get("LOOK_LEDGER") or os.path.join(os.path.expanduser("~"), "ue-look-cards.csv")
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and "=" not in x and (i == 0 or a[i - 1] != "--ledger")]
    game, seed = pos[0], int(pos[1]); fixed = dict(x.split("=", 1) for x in a if "=" in x and not x.startswith("--"))
    for k in fixed:
        if k not in FIELDS: sys.exit("unknown field %r (fields: %s)" % (k, ", ".join(FIELDS)))
    board = "--board" in a
    rows = list(csv.DictReader(open(ledger, newline=""))) if os.path.exists(ledger) else []
    last = [r for r in rows if r.get("game") != game][-5:]
    free = [k for k in FIELDS if k not in fixed]
    if board:
        last = []
        note("board-fixed (%d of %d fields from the board): the last-5 rule is skipped" % (len(fixed), len(FIELDS)))
    elif len(free) < 3 and last:
        last = []
        note("only %d field(s) left to draw (%s): the last-5 rule cannot be met and is skipped; if the board fixed them, "
             "pass --board" % (len(free), ", ".join(free) or "none"))
    seed, c = pick(seed, fixed, last)
    row = {"game": game, "seed": seed, **c, "board": "yes" if board else ""}
    print(",".join(str(row[k]) for k in COLS))
    if "--append" in a:
        new = not os.path.exists(ledger)
        head = COLS + ["board"]
        if not new:
            with open(ledger, newline="") as f:
                head = next(csv.reader(f), head) or head    # an older ledger keeps its own columns
        with open(ledger, "a", newline="") as f:
            w = csv.DictWriter(f, head, extrasaction="ignore")
            if new: w.writeheader()
            w.writerow(row)
        note("appended to %s" % ledger)


if __name__ == "__main__":
    assert draw(1, {"rig": "dusk"})["time"] in ("golden hour", "blue hour")
    s, c = pick(7, {}, [draw(7, {})]); assert s != 7 and sum(c[k] != draw(7, {})[k] for k in FIELDS) >= 3
    allf = {k: v[0] for k, v in FIELDS.items()}
    assert pick(1, allf, [dict(allf)], tries=50, quiet=True)[1] == allf    # every field fixed and a same card in the ledger: no hang
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(sys.argv[1:])
