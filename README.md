# World

World is an early Python real-time strategy game prototype. Choose **New game**,
name your world, then choose **Start Game**. This generates a map of 975 land
and sea hexes and saves it to `saves/<world name>.json` before opening the map.
On the same screen, you can name both sides and choose a different color for
each. The default names are **Player** and **Computer**.
The `saves/` folder is created in the directory you launch from. Choose a
different name if a save already exists. **Load Game** opens the save folder
when it exists, and **Exit** closes the app.

Each capital hex uses its owner's color. Unowned land is pale sand and sea is
aqua. Select a capital to see its city and owner names. Select your own capital and choose
**Rename** to change it. Other hex panels show **Sea** or **Land**. Use **Close**
to return to the full map. Drag the divider to the left of the hex panel to resize it.
Scroll over the map to zoom at the pointer, or use **−** and **+** in the footer.
Drag with the middle or right mouse button to pan. **Fit map** restores the full view.

Each capital starts with 1,000 manpower, 1,000 food, 1,000 energy, and 10
factories. **Increase** adds one unit to the selected stat in your capital.
Manpower requires one food per unit, and factories require 100 energy each.
Food and energy set capacity and stay at their current totals when manpower
or factories increase. The computer capital shows its stats without controls.
Ordinary land hexes show randomly generated stats. Manpower, food, and energy
range from 0 to 1,000, and factories from 0 to 10.
The same food and energy limits apply. Older saves get land stats on load.

Games start at **Round 1**. Choose **Next round** in the top-right to advance
by one round. You can increase each resource once per round, provided its
capacity requirement is met. Used increases stay disabled when you reload a save.

Land provinces show **Land Division** controls. Coastal land also shows **Navy Fleet**
controls. You can produce and deploy from your capital and captured provinces. Each order reserves
1,000 manpower and 10 factories for the current round. **Next round** restores
that capacity and makes the order ready to deploy. Choose **Deploy**, then click
a highlighted empty neighboring hex. Divisions deploy on land, and fleets deploy
at sea. Press **Esc** to cancel placement.

Each controlled tile provides two unit slots, up to 20 per player. Divisions
and fleets share the limit, including queued, ready, and deployed units. With
only your capital under your control, you have two slots.

Select a unit's square marker to open its details, or click the surrounding hex
to open the province panel. Newly deployed units can move and use **Attack**,
**Conquer**, or the Navy unit's **Deploy** starting the next round.
Choose **Move** to highlight destinations. A division can move one
land hex per round. A fleet can move up to three connected sea hexes in a single
move per round. Units cannot enter or pass through an occupied hex. Positions
and movement status are saved.

Units start with 100 health, attack, and defence. Moving costs 50 defence, down
to a minimum of zero. **Repair** and **Resupply** queue a 10-point gain to health
or attack for the next round. Land units use **Entrench** to queue the same gain
to defence. Fleets regain 10 defence automatically after a round in which they
stay put. All stats are capped at 100.

Each unit action can be used once per round. Land units choose one of **Move**,
**Delete**, **Attack**, or **Conquer**. Fleets choose one of **Move**, **Delete**,
**Attack**, or **Deploy**. Confirming **Delete** removes the unit and frees its slot.
**Conquer** claims the neutral land hex under the unit
when the next round starts. Pending claims show diagonal stripes in the
claiming side's color. A claimed province uses its owner's solid color, adds
two unit slots up to the cap, and can produce units using only its own
manpower and factories. Raise each province's resources using its **Increase**
buttons. Units deploy beside the province that produced them.
**Attack** is a placeholder. A fleet's **Deploy** highlights adjacent empty land
hexes. Choose one to convert the fleet into a land division on that hex. Landing
keeps the unit's name and stats and leaves ownership unchanged. **Esc** cancels
placement without spending the action.

Use **Save game** in the bottom-right to save the map, both players, their
capital names and resources, and the current round. **Exit** beside it returns
to the start menu. Save before exiting if you want to resume that world later.
Saves without a round counter open at **Round 1**.
Older saves keep their original map size. Their coastal hexes become land when
loaded, and opening a save leaves the file on disk intact.

## Run locally

From the repository root, run:

```sh
poetry install
poetry run world
```

The game requires Poetry 2, Python 3.9 or later with Tkinter, and a graphical
desktop. Game code lives in `src/world/`.

## Development checks

Run `poetry install` to install the development tools, then use these targets
from the repository root.

| Target | What it does |
| --- | --- |
| `make` or `make check` | Run unit tests, lint, and check formatting |
| `make test` | Run the standard-library unit tests without a display |
| `make lint` | Check Python code and import order with Ruff |
| `make format-check` | Check formatting without editing files |
| `make format` | Apply Ruff formatting |
| `make fix` | Apply safe lint fixes and format the Python files |

## Code layout

| File | Responsibility |
| --- | --- |
| `src/world/__main__.py` | Application entry point and start menu |
| `src/world/maps/hexes.py` | Hex tile data, grid dimensions, and geometry |
| `src/world/maps/model.py` | Player and world state |
| `src/world/maps/generation.py` | Terrain generation and capital placement |
| `src/world/maps/canvas.py` | Map drawing and click targets |
| `src/world/capitals/` | Capital names and resource rules |
| `src/world/screens/` | New game form, game layout, and capital controls |
| `src/world/save_file.py` | Local JSON save files and load validation |
