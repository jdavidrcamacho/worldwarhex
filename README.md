# World

World is an early Python real-time strategy game prototype. Choose **New game**
to generate a hex map with land, sea, and coastal tiles split evenly between the
two. Choose **Load Game** to open a saved world, or **Exit** to close the app.

The **H** and **C** markers show the human and computer capitals. Click any hex
to open the **Hex details** panel. A capital hex displays **Capital City**.
Use **Close** to return to the full map.

While playing, choose **Save game** and pick a location for the JSON save file.
It stores the map, both players, and their capitals. In-game **Exit** returns to
the start menu. Save before exiting if you want to resume that world later.

## Run locally

From the repository root, run:

```sh
poetry install
poetry run world
```

The game requires Poetry 2, Python 3.9 or later with Tkinter, and a graphical
desktop. Game code lives in `src/world/`.

## Code layout

| File | Responsibility |
| --- | --- |
| `src/world/__main__.py` | Application entry point and start menu |
| `src/world/game_screen.py` | In-game layout, hex selection, and details panel |
| `src/world/map_canvas.py` | Hex and capital rendering, including click targets |
| `src/world/map_model.py` | Tiles, players, terrain generation, and capital placement |
| `src/world/save_file.py` | Local JSON save files and load validation |
