# World War Hex

![World War Hex map with two continents, outlined player territories, numbered units, and striped pending conquests](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to five players.

## Install and play

Requires Python 3.9 or later with Tkinter and a graphical desktop.
World War Hex is available on PyPI, install and launch it from an active
Python virtual environment:

```sh
python -m pip install world-war-hex
world-war-hex
```

## How to play

- Choose **Skirmish** to start a **New Game** or use **Load Game** to resume a save.
  In a new game, name the world, choose a map type and size, and set each
  player's name, color, and controller.

- Click a hex to inspect the province, or click a unit marker to give it orders.

- **Next turn** passes control to the next human and runs any intervening computer turns.

- Losing your capital eliminates you. The last surviving player wins, and
  simultaneous elimination can end in a draw.

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.
Each controlled tile adds one unit slot, up to 20 per player. Land and naval units share this limit.

- Open **Statistics** to compare every human and computer player. Available units
  can still act this round. Built, destroyed and lost counts accumulate across rounds.
  Production shows queued and ready units. The Resources tab excludes reserved manpower
  and factories. History includes the last round recap when available.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** or **R** for statistics,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.
