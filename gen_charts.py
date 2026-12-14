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

    # Each spot, as the app shows it. The chart codes "0"-"3" stand for the trainer's actions in
    # `trainer` (code "0" first). `labels` are the drill's buttons for fold, call and raise, None
    # where the trainer's drill doesn't offer one. `twin` is the spot for the same seat on the
    # other side of 15bb/20bb. OK on the Flipper steps through the spots in this order.
    spots = [
        dict(id="push", name="Push", stacks=short, actions=["SHOVE"], blank="FOLD", twin="open", fn=push,
             seat="Button", situation="You act first", trainer=["fold", "shove"], labels=["Fold", None, "All-in"]),
        dict(id="call", name="Call", stacks=short, actions=["CALL"], blank="FOLD", twin="defend", fn=call,
             seat="Big blind", situation="They went all-in", trainer=["fold", "call"], labels=["Fold", "Call", None]),
        dict(id="slimp", name="vs Limp", stacks=short, actions=["SHOVE"], blank="CHECK", twin="mlimp", fn=slimp,
             seat="Big blind", situation="They limped", trainer=["call", "shove"], labels=[None, "Check", "All-in"]),
        dict(id="open", name="Open", stacks=mid, actions=["RAISE", "LIMP"], blank="FOLD", twin="push", fn=open_,
             seat="Button", situation="You act first", trainer=["fold", "raise", "call"], labels=["Fold", "Limp", "Raise"]),
        dict(id="defend", name="Defend", stacks=mid, actions=["ALL-IN", "3-BET", "CALL"], blank="FOLD", twin="call", fn=defend,
             seat="Big blind", situation="They raised", trainer=["fold", "shove", "three", "call"], labels=["Fold", "Call", "Re-raise"]),
        dict(id="vjam", name="Call", stacks=mid, actions=["CALL"], blank="FOLD", twin="call", fn=vjam,
             seat="Button", situation="You raised, they went all-in", trainer=["fold", "call"], labels=["Fold", "Call", None]),
        dict(id="mlimp", name="vs Limp", stacks=mid, actions=["RAISE"], blank="CHECK", twin="slimp", fn=mlimp,
             seat="Big blind", situation="They limped", trainer=["call", "raise"], labels=[None, "Check", "Raise"]),
    ]
    index = {spot["id"]: i for i, spot in enumerate(spots)}

    # The drill's answers, as the trainer's norm(): every bet or raise is "r".
    def answer(act):
        return {"fold": "f", "call": "c"}.get(act, "r")

    BLUFF_ACTS = {"three", "four", "jam"}
    WHEEL_ACES = ["A5s", "A4s", "A3s", "A2s"]

    def bluffy(h):
        rv = 14 - ri(h[1])
        return len(h) == 3 and h[2] == "s" and (rv <= 5 if h[0] == "A" else rv <= 9)

    def close_alts(act_at, i, j):
        """The trainer's closeAlts(): other actions that are also fine on a borderline hand."""
        act = act_at(i, j)
        if act == "na":
            return set()
        hand = hand_at(i, j)
        alts = set()
        if hand in WHEEL_ACES[1:]:
            k = ri(WHEEL_ACES[WHEEL_ACES.index(hand) - 1][1])
            up = act_at(0, k)
            if up in BLUFF_ACTS and up != act:
                alts.add(up)
        for dr, dc in ([(1, 1)] if i == j else [(1, 0), (0, 1)]):
            rr, cc = i + dr, j + dc
            if rr > 12 or cc > 12 or (rr == cc and i != j):
                continue
            a = act_at(rr, cc)
            if a in BLUFF_ACTS and bluffy(hand_at(rr, cc)) and act not in BLUFF_ACTS:
                continue
            if a != act and a != "na":
                alts.add(a)
        return alts

    chart_blocks, alt_blocks = [], []
    for p in PROFILES:
        chart_spots, alt_spots = [], []
        for sp in spots:
            charts, alts = [], []
            for s in stacks:
                if s not in sp["stacks"]:
                    charts.append("            NULL,")
                    alts.append("            NULL,")
                    continue
                grid = ["".join(sp["fn"](p, s, hand_at(i, j)) for j in range(13)) for i in range(13)]
                act_at = lambda i, j: "na" if grid[i][j] == NA else sp["trainer"][int(grid[i][j])]
                alt_grid = []
                for i in range(13):
                    row = ""
                    for j in range(13):
                        right = answer(act_at(i, j)) if grid[i][j] != NA else None
                        mask = sum({"f": 1, "c": 2, "r": 4}[x] for x in {answer(a) for a in close_alts(act_at, i, j)} if x != right)
                        row += str(mask)
                    alt_grid.append(row)
                played = sum(combos(hand_at(i, j)) for i in range(13) for j in range(13) if grid[i][j] not in (BLANK, NA))
                pct = int(played * 100 / 1326 + 0.5)  # rounded as Math.round in the trainer
                mixed = sum(c != "0" for row in alt_grid for c in row)
                print(f"{p:6} {sp['name']:7} {s:2}bb: plays {pct}%, {mixed} mixed hands")
                charts.append(f"            /* {sp['name']} {s}bb, {pct}% */\n" + "\n".join(f'            "{r}"' for r in grid) + ",")
                alts.append(f"            /* {sp['name']} {s}bb */\n" + "\n".join(f'            "{r}"' for r in alt_grid) + ",")
            chart_spots.append(f"        {{ /* {sp['name']} */\n" + "\n".join(charts) + "\n        },")
            alt_spots.append(f"        {{ /* {sp['name']} */\n" + "\n".join(alts) + "\n        },")
        chart_blocks.append(f"    {{ /* {p} */\n" + "\n".join(chart_spots) + "\n    },")
        alt_blocks.append(f"    {{ /* {p} */\n" + "\n".join(alt_spots) + "\n    },")

    q = lambda x: "NULL" if x is None else f'"{x}"'
    spot_defs = "\n".join(
        f'    {{{q(sp["name"])}, {0 if sp["stacks"] is short else 1}, {len(sp["actions"])}, '
        f'{{{", ".join(q(a) for a in sp["actions"])}}}, {q(sp["blank"])}, {index[sp["twin"]]},\n'
        f'     {q(sp["seat"])}, {q(sp["situation"])}, {q("".join(answer(t) for t in sp["trainer"]))}, '
        f'{{{", ".join(q(x) for x in sp["labels"])}}}}}, /* {i}: {sp["id"]} */'
        for i, sp in enumerate(spots)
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
        "    const char* seat;\n"
        "    const char* situation; /* as the trainer's drill puts it */\n"
        "    const char* answers; /* the drill answer for codes '0'-'3': 'f' fold, 'c' call, check or limp, 'r' any bet */\n"
        "    const char* labels[3]; /* the drill's buttons for fold, call and raise; NULL where there is none */\n"
        "} PfSpot;\n\n"
        f"#define PF_SPOT_COUNT {len(spots)}\n"
        "static const PfSpot PF_SPOTS[PF_SPOT_COUNT] = {\n" + spot_defs + "\n};\n\n"
        "/* [profile][spot][stack]: 13 rows of 13 hands, A to 2. Column > row is suited, column < row\n"
        " * offsuit, column == row a pair. '1'-'3' is the spot's action, '0' its blank action, '-' a hand that\n"
        " * never reaches the spot. NULL where the spot isn't played at that stack.\n"
        " * Profile 0 standard, 1 low-stakes league. */\n"
        "static const char* const PF_CHARTS[2][PF_SPOT_COUNT][PF_STACK_COUNT] = {\n"
        + "\n".join(chart_blocks)
        + "\n};\n\n"
        "/* Mixed hands, laid out as PF_CHARTS: the other drill answers that also count, as the trainer's\n"
        " * closeAlts(), as a digit: fold 1 + call 2 + raise 4. '0' for none. */\n"
        "static const char* const PF_ALTS[2][PF_SPOT_COUNT][PF_STACK_COUNT] = {\n"
        + "\n".join(alt_blocks)
        + "\n};\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
