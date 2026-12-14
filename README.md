# Push/Fold for Flipper Zero

The [Heads-Up Trainer](../HeadsUpTrainer)'s heads-up push/fold charts (5–15bb, no ante) on a Flipper Zero.

The left side is the 13×13 chart: hands in the range are solid, the rest are dots. Pairs run down the diagonal, suited hands are above it and offsuit hands below, as in the trainer.

The right side shows:

- the chart (Push: the button shoves; Call: the big blind calls a shove) and its stack
- the player type: Standard, or Low-stakes (the trainer's low-stakes league)
- the hand under the cursor, and whether to shove, call or fold it
- every stack depth, filled where that hand is in range, with the chart's stack underlined
- the share of all hands in the range

## Controls

| Button | Does |
| --- | --- |
| D-pad | Move the cursor |
| OK | Switch between Push and Call |
| Hold OK | Next stack depth |
| Hold Back | Switch between Standard and Low-stakes |
| Back | Exit |

## Build and install

Needs Python and [ufbt](https://pypi.org/project/ufbt/) (`pip install ufbt`). Close qFlipper first, including from the system tray: it holds the Flipper's USB port. From this folder:

```powershell
python -m ufbt launch
```

That builds the app, copies it to `apps/Games` on the SD card and starts it. Afterwards it's under Apps → Games → Push/Fold. `python -m ufbt` alone just builds it, to `dist/pushfold.fap`.

## When the charts change

`chart_data.h` is generated from `SOLVED` in `heads-up-trainer.html`, read from `../HeadsUpTrainer` next to this folder. After changing the charts there:

```powershell
python gen_charts.py
```

If the trainer is somewhere else, give its path: `python gen_charts.py path\to\heads-up-trainer.html`.
