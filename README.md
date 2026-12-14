# World War Hex

![World War Hex map with two continents, outlined player territories, numbered units, and striped pending conquests](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to five players.

## Install and play

Requires Python 3.9 or later with Tkinter and a graphical desktop.
Once World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- **New game** lets you name the world, choose a map type and size, and set each
  player's name, color, and controller. **Pangaea** (default) is one continent
  ringed by ocean. **Inland Sea** puts connected land around a central sea.
  Maps can be 28 × 18, 39 × 25 (default), 56 × 36, or 78 × 50 hexes.
  **Goes first** defaults to **Random**. The first save goes in `saves/`.
- Click a hex to inspect the province, or click a unit marker to give it orders.
  Scroll to zoom, drag with the middle or right mouse button to pan, and press
  **Esc** to cancel targeting.
- **Next turn** passes control to the next human and runs any intervening computer turns.
  A new round starts when the turn order wraps. With one human, use **Next round**.
- Move a land unit onto a neutral or enemy province, then use **Conquer** when
  its tactical action is available. The province changes hands at the end of
  the round if the unit survives. Captures keep resources and clear production.
- Losing your capital eliminates you. The last surviving player wins, and
  simultaneous elimination can end in a draw. To watch a match from the start,
  set every controller to **Computer** in **New game**. In spectator mode,
  **Next round** runs one full round for the computer players.

Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.

## Develop

For an editable install, run these commands from the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
world-war-hex
```

Source changes take effect the next time you launch the game.
Run `poetry install` with Poetry 2 to install the development tools.

`make run-tests` runs the unit tests, which mirror the source tree
under `tests/world/`. `make fix-format` applies Ruff lint fixes and formatting.

World-level rules are in `src/world/rules/`. Map data and rendering are in
`src/world/maps/`, Tkinter screens are in `src/world/screens/`, and save
decoding is in `src/world/saves/`.
