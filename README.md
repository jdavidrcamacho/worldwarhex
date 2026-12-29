# World War Hex

![](src/world/assets/world-war-hex.png)

World War Hex is a hex-grid strategy game for two to six players.

## Experimental C++ edition

On the `cpp-rewrite` branch, run `make run-native` to build and launch the
native desktop game. See the [C++ build and testing guide](cpp/README.md)
for dependencies and compatibility notes. The Python edition remains
available for comparison.

## System requirements

World War Hex requires a graphical desktop and Python 3.9 or later with
Tkinter. No dedicated graphics card is required.

| Component | Minimum | Recommended |
| --- | --- | --- |
| Processor | Dual-core | Modern CPU with strong single-core performance |
| System memory | 4 GB RAM | 8 GB RAM |
| Game window | 630 × 540 pixels | 1000 × 720 pixels or larger |

CPU and memory figures are estimates. The game enforces the minimum window
size and opens at 1000 × 720 by default.

To shorten the wait between turns, turn off battle animations in **Settings**
to skip computer playback.

## Install and play the Python edition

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

- Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**.
Each controlled tile adds one unit slot, up to 35 per player.

- Open **Statistics** to compare players.

## Victory modes

Choose a mode in New Game. All claims resolve together at the end of the round.

- **Capital Conquest** (default) eliminates a player when their capital falls. Their remaining land becomes neutral. The last survivor wins, or simultaneous defeats can produce a draw.
- **Total Conquest** eliminates a player only after losing their last province. The last survivor wins.
- **Territorial Domination** requires 51–100% of all land, including neutral land and excluding sea. The default is 70%. Even the last survivor must reach the target.

## Saving a match

The game keeps a rolling checkpoint in the `autosaves` folder next to the manual
save. Saving under a new name redirects future checkpoints to that name.

## Map keyboard shortcuts

Click the map to focus it, then use **N** for the next available unit,
**M** for the minimap, **P** or **R** for statistics,
**Ctrl+S** to save, **Ctrl+Enter** to end the turn and **Esc** to cancel
targeting or close the selection.

## Map views, display settings and replay

- Open **Settings** from the main menu or a match. Preferences last until the app closes. Turning off battle animations also stops the menu simulation and skips computer playback.
- Use the view selector above the map. **Threat** shows where opposing units can attack this round. **Supply** shows the active player's repair coverage. **Economic** uses provincial stocks. **Infrastructure** highlights industrial centres and coastal access. **Terrain** hides armies, ownership and capitals.
- Zoom in for terrain and settlement details. A gold chevron marks experience, sandbags mark land units with defence above zero and dimmed counters indicate spent actions. Hover a legal target to preview an order.
- Press **M** to toggle the minimap. Click or drag to navigate, scroll over it to resize and right-click to switch between terrain and political colours.
- Press **P** and open **Trends & replay** to compare armies, territory and available resources. In **Built vs lost**, solid lines show completed units and dashed lines show losses. Choose **Map replay** to scrub or play territory changes. Round snapshots begin when the match opens and are discarded on exit.
