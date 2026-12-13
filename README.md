# World War Hex

![World War Hex map with sandy hex continents, teal seas, unit markers, and striped pending claims](src/world/assets/world-war-hex.png)

World War Hex is a Python hex-grid strategy game for two to five players. Local human
players share one screen and take turns. Computer players develop provinces, build units, expand, and fight on their turns.

## Play

Requires Python 3.9 or later with Tkinter, Poetry 2, and a graphical desktop.

```sh
poetry install
make play-game
```

- **New game** lets you name the world, choose a map type, and set each player's
  name, color, and controller. **Goes first** defaults to **Random**. The first
  save goes in `saves/`.
- Click a hex to inspect the province, or click a unit marker to give it orders.
  Scroll to zoom, drag with the middle or right mouse button to pan, and press
  **Esc** to cancel targeting.
- **Next turn** passes control to the next human and runs any intervening computer turns.
  A new round starts when the turn order wraps. With one human, use **Next round**.
- Use **Save game** to keep your progress and **Load Game** to resume it.

Produce **Infantry**, **Artillery**, and **Tanks** from controlled land.
Coastal provinces can also build **Transports** and **Destroyers**. Each type
has its own costs, stat limits, movement range, and map symbol. Transports
can land as Infantry. Embarkation is reserved for a future version.

## Develop

`make run-tests` runs the unit tests, which mirror the source tree under `tests/world/`. `make fix-format` applies Ruff lint fixes
and formatting.

Game rules and map rendering are in `src/world/maps/`, Tkinter screens are in
`src/world/screens/`, and save decoding is in `src/world/saves/`.
