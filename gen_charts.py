"""Write chart_data.h for the Flipper app from the Heads-Up Trainer's charts.

Reads SOLVED, LEAGUE_RAISE and LIMP_RAISE in the trainer and works out each hand's action the
way the trainer's chartAction() does, so the Flipper shows exactly what the
trainer shows. Run it again after the charts change:

    python gen_charts.py [path/to/heads-up-trainer.html]

With no path it reads ../HeadsUpTrainer/heads-up-trainer.html.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "HeadsUpTrainer" / "heads-up-trainer.html"
OUT = HERE / "chart_data.h"

R = "AKQJT98765432"
PROFILES = ["std", "league"]
BLANK, NA = "0", "-"  # BLANK is the spot's passive action: fold, or check against a limp


def ri(r):
    return R.index(r)


def parse_range(text):
    """Same rules as parseRange() in the trainer."""
    out = set()
    for raw in text.split(","):
        t = raw.strip()
        if not t:
            continue
        if m := re.fullmatch(r"([AKQJT2-9])\1(\+)?", t):
            k0 = ri(m[1])
            out.update(R[k] * 2 for k in range(k0 + 1)) if m[2] else out.add(m[1] * 2)
        elif m := re.fullmatch(r"([AKQJT2-9])\1-([AKQJT2-9])\2", t):
            a, b = ri(m[1]), ri(m[2])
            out.update(R[k] * 2 for k in range(min(a, b), max(a, b) + 1))
        elif m := re.fullmatch(r"([AKQJT2-9])([AKQJT2-9])([so])(\+)?", t):
            h, lo = ri(m[1]), ri(m[2])
            if m[4]:
                out.update(R[h] + R[k] + m[3] for k in range(h + 1, lo + 1))
            else:
                out.add(m[1] + m[2] + m[3])
        elif (m := re.fullmatch(r"([AKQJT2-9])([AKQJT2-9])([so])-([AKQJT2-9])([AKQJT2-9])([so])", t)) and m[1] == m[4] and m[3] == m[6]:
            a, b = ri(m[2]), ri(m[5])
            out.update(m[1] + R[k] + m[3] for k in range(min(a, b), max(a, b) + 1))
        else:
            sys.exit(f"Bad range token: {t}")
    return out


def hand_at(i, j):
    if i == j:
        return R[i] * 2
    return R[i] + R[j] + "s" if i < j else R[j] + R[i] + "o"


def combos(h):
    return 6 if len(h) == 2 else 4 if h[2] == "s" else 12


def load(html):
    body = re.search(r"const SOLVED = (\{.*?\n  \});", html, re.S)
    short = re.search(r"const STACKS_SHORT = \[([\d,\s]+)\];", html)
    mid = re.search(r"const STACKS_MID = \[([\d,\s]+)\];", html)
    league_raise = re.search(r"const LEAGUE_RAISE = parseRange\('([^']*)'\);", html)
    limp_raise = re.search(r"const LIMP_RAISE = parseRange\('([^']*)'\);", html)
    if not (body and short and mid and league_raise and limp_raise):
        sys.exit("Could not find SOLVED, STACKS_SHORT, STACKS_MID, LEAGUE_RAISE or LIMP_RAISE in the trainer")
    js = body[1]
    js = re.sub(r"(\w+):\s", r'"\1": ', js)
    js = js.replace("'", '"')
    js = re.sub(r",(\s*[}\]])", r"\1", js)
    solved = json.loads(js)

    def ranges(o):
        return parse_range(o) if isinstance(o, str) else {k: ranges(v) for k, v in o.items()}

    stacks = lambda m: [int(s) for s in m[1].split(",")]
    return ranges(solved), stacks(short), stacks(mid), parse_range(league_raise[1]), parse_range(limp_raise[1])


def main():
    T, short, mid, LEAGUE_RAISE, LIMP_RAISE = load(HTML.read_text(encoding="utf-8"))
    stacks = short + mid

    # The action code for a hand in each spot, as in the trainer's chartAction(): "1"-"3" for the
    # spot's actions, BLANK for fold (check against a limp), NA for a hand that never gets there.
    def push(p, s, h):
        return "1" if h in T["push"][p][str(s)] else BLANK

    def call(p, s, h):
        return "1" if h in T["call"][p][str(s)] else BLANK

    def open_(p, s, h):
        if h not in T["mopen"][str(s)]:
            return BLANK
        return "1" if p == "std" or h in LEAGUE_RAISE else "2"

    def defend(p, s, h):
        for code, key in (("1", "reshove"), ("2", "three"), ("3", "flat")):
            if h in T[key][p][str(s)]:
                return code
        return BLANK

    def vjam(p, s, h):
        if h not in T["mopen"][str(s)] or (p == "league" and h not in LEAGUE_RAISE):
            return NA
        return "1" if h in T["vjam"][p][str(s)] else BLANK

    def slimp(p, s, h):  # 5-15bb: all-in or check
        return "1" if h in T["limpjam"][p][str(s)] else BLANK

    def mlimp(p, s, h):  # 20-40bb: the deep-stack chart, as in the trainer
        return "1" if h in LIMP_RAISE else BLANK

    # Each spot: its id, its name, the stacks it covers, its actions (coded "1", "2", "3"), its
    # passive action (coded BLANK), the spot it becomes when the stack crosses between 15bb and
    # 20bb (the same seat), and its codes. OK on the Flipper steps through them in this order.
    spots = [
        ("push", "Push", short, ["SHOVE"], "FOLD", "open", push),
        ("call", "Call", short, ["CALL"], "FOLD", "defend", call),
        ("slimp", "vs Limp", short, ["SHOVE"], "CHECK", "mlimp", slimp),
        ("open", "Open", mid, ["RAISE", "LIMP"], "FOLD", "push", open_),
        ("defend", "Defend", mid, ["ALL-IN", "3-BET", "CALL"], "FOLD", "call", defend),
        ("vjam", "Call", mid, ["CALL"], "FOLD", "call", vjam),
        ("mlimp", "vs Limp", mid, ["RAISE"], "CHECK", "slimp", mlimp),
    ]
    index = {spot[0]: i for i, spot in enumerate(spots)}

    profile_blocks = []
    for p in PROFILES:
        spot_blocks = []
        for _, name, spot_stacks, _, _, _, fn in spots:
            entries = []
            for s in stacks:
                if s not in spot_stacks:
                    entries.append("            NULL,")
                    continue
                grid = ["".join(fn(p, s, hand_at(i, j)) for j in range(13)) for i in range(13)]
                played = sum(combos(hand_at(i, j)) for i in range(13) for j in range(13) if grid[i][j] not in (BLANK, NA))
                pct = int(played * 100 / 1326 + 0.5)  # rounded as Math.round in the trainer
                print(f"{p:6} {name:7} {s:2}bb: plays {pct}%")
                rows = "\n".join(f'            "{row}"' for row in grid)
                entries.append(f"            /* {name} {s}bb, {pct}% */\n{rows},")
            spot_blocks.append(f"        {{ /* {name} */\n" + "\n".join(entries) + "\n        },")
        profile_blocks.append(f"    {{ /* {p} */\n" + "\n".join(spot_blocks) + "\n    },")

    spot_defs = "\n".join(
        f'    {{"{name}", {0 if st is short else 1}, {len(acts)}, {{{", ".join(chr(34) + a + chr(34) for a in acts)}}}, "{blank}", {index[twin]}}}, /* {i}: {sid} */'
        for i, (sid, name, st, acts, blank, twin, _) in enumerate(spots)
    )
    OUT.write_text(
        "/* Generated by gen_charts.py from heads-up-trainer.html. Do not edit by hand. */\n"
        "#pragma once\n#include <stddef.h>\n#include <stdint.h>\n\n"
        f"#define PF_STACK_COUNT {len(stacks)}\n"
        f"#define PF_SHORT_COUNT {len(short)} /* the first stacks are push/fold; the rest are 20-40bb */\n"
        f"static const uint8_t PF_STACKS[PF_STACK_COUNT] = {{{', '.join(map(str, stacks))}}};\n\n"
        "typedef struct {\n"
        "    const char* name;\n"
        "    uint8_t family; /* 0: the push/fold stacks, 1: the 20-40bb stacks */\n"
        "    uint8_t action_count;\n"
        "    const char* actions[3]; /* the actions coded '1', '2' and '3' in the charts */\n"
        "    const char* blank; /* the action coded '0': fold, or check against a limp */\n"
        "    uint8_t twin; /* the spot for the same seat on the other side of 15bb/20bb */\n"
        "} PfSpot;\n\n"
        f"#define PF_SPOT_COUNT {len(spots)}\n"
        "static const PfSpot PF_SPOTS[PF_SPOT_COUNT] = {\n" + spot_defs + "\n};\n\n"
        "/* [profile][spot][stack]: 13 rows of 13 hands, A to 2. Column > row is suited, column < row\n"
        " * offsuit, column == row a pair. '1'-'3' is the spot's action, '0' its blank action, '-' a hand that never\n"
        " * reaches the spot. NULL where the spot isn't played at that stack.\n"
        " * Profile 0 standard, 1 low-stakes league. */\n"
        "static const char* const PF_CHARTS[2][PF_SPOT_COUNT][PF_STACK_COUNT] = {\n"
        + "\n".join(profile_blocks)
        + "\n};\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
