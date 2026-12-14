# Push/Fold for Flipper Zero

The [Heads-Up Trainer](../HeadsUpTrainer)'s heads-up charts (no ante) on a Flipper Zero: push/fold at 5–15bb, and the solved charts for 20–40bb.

## The charts

| Stacks | Chart | Spot | Actions |
| --- | --- | --- | --- |
| 5–15bb | Push | Button, first to act | Shove / Fold |
| 5–15bb | Call | Big blind, facing an all-in | Call / Fold |
| 5–15bb | vs Limp | Big blind, facing a limp | Shove / Check |
| 20–40bb | Open | Button, first to act | Raise (a min-raise) / Fold; against a low-stakes player, Raise / Limp / Fold |
| 20–40bb | Defend | Big blind, facing a min-raise | All-in / 3-bet (to 6bb) / Call / Fold |
| 20–40bb | Call | Button, raised and facing an all-in | Call / Fold |
| 20–40bb | vs Limp | Big blind, facing a limp | Raise / Check |

Each chart comes in two versions: Standard, and Low-stakes (the trainer's low-stakes league). As in the trainer, vs Limp at 20–40bb is the deep-stack chart, the same at every stack and against every player.

## The screen

The left side is the 13×13 chart: pairs run down the diagonal, suited hands are above it and offsuit hands below, as in the trainer. Each hand is marked with its action:

- solid: Shove, Call, Raise or All-in
- checker: Limp or 3-bet
- small square: Call in Defend
- dot: Fold, or Check against a limp
- blank: a hand that never gets here (in Call at 20–40bb, the hands the button didn't raise)

The right side shows:

- the chart, its stack and the player type
- the hand under the cursor and what to do with it at this stack (a dash if it never gets here)
- every stack the chart is played at, with this chart's stack highlighted and the hand's mark under each
- the share of all hands that play rather than fold (against a limp, that raise or shove rather than check)

## Controls

| Button | Does |
| --- | --- |
| D-pad | Move the cursor |
| OK | Next chart at this stack |
| Hold OK | Next stack, from 5bb up to 40bb and round again. Between 15bb and 20bb each chart becomes the one for the same seat: Push becomes Open, Call becomes Defend, and vs Limp stays vs Limp |
| Hold Back | Switch between Standard and Low-stakes |
| Back | Exit |

## Build and install

Needs Python and [ufbt](https://pypi.org/project/ufbt/) (`pip install ufbt`). Close qFlipper first, including from the system tray: it holds the Flipper's USB port. If Push/Fold is open on the Flipper, exit it too: ufbt can't close it. From this folder:

```powershell
python -m ufbt launch
```

That builds the app, copies it to `apps/Games` on the SD card and starts it. Afterwards it's under Apps → Games → Push/Fold. `python -m ufbt` alone just builds it, to `dist/pushfold.fap`.

## When the charts change

`chart_data.h` is generated from `SOLVED`, `LEAGUE_RAISE` and `LIMP_RAISE` in `heads-up-trainer.html`, read from `../HeadsUpTrainer` next to this folder. After changing the charts there:

```powershell
python gen_charts.py
```

If the trainer is somewhere else, give its path: `python gen_charts.py path\to\heads-up-trainer.html`.
