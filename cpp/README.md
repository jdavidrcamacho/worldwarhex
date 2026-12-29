# World War Hex · C++ edition

This branch builds a native Linux game alongside the original Python edition.
It uses C++17 for the simulation, saves, AI, rendering and event handling.
The desktop uses Tcl/Tk 8.6 for widgets, dialogs, bindings and the canvas.
There is no Python interpreter in the native executable.

## Build and play

Run the following from the repository root on Ubuntu or Debian. The first
command is only needed if the build dependencies are missing.

```sh
sudo apt install build-essential pkg-config tk-dev nlohmann-json3-dev
make -j2 native
make run-native
```

The executable reads the original PNG artwork from `src/world/assets`
relative to its location. Keep it in `cpp/`. To load a match directly,
run `./cpp/world-war-hex path/to/match.json`. New games use the current
working directory's `saves/` folder. Each turn writes a separate
`autosaves/<name>.autosave.json` beside the manual save. Open a copy of
important campaigns while testing the port.

Skirmish lets each player choose human control or an AI personality.
Select a hex to see unit orders and province management. Right-drag to
pan, scroll to zoom, and press N to cycle through available units. Use M
for the minimap, P for statistics, Ctrl+Return for the next turn, Ctrl+S
to save and Esc to cancel targeting.

## Checks

```sh
make test-native
make test-native-ui
```

The engine checks run without a display. The desktop check needs a Tk
display and runs from a temporary directory. It exercises the six-player
form, previews, production, playback, display modes and statistics.
For nonstandard header locations, pass `JSON_INCLUDE=/path/to/include`
where the directory contains `nlohmann/json.hpp`.

## Code map

- `game.hpp` defines the board, unit specifications and simulation interface.
- `maps.cpp` builds the staggered hex grid, terrain and initial capitals.
- `rules.cpp` resolves orders, combat, production, supply and victory.
- `ai.cpp` runs computer seats and advances the turn order.
- `save.cpp` reads JSON formats 6 and 7 and atomically writes format 7.
- `ui.hpp` and `main.cpp` connect Tk to the menus and match setup.
- `screen.cpp`, `render.cpp` and `timeline.cpp` implement the match,
  map views, statistics and territory replay.
- `tests.cpp` exercises the engine. The desktop smoke test runs through
  the executable's `--smoke-test` option in an empty working directory.

## Compatibility

This is an experimental port. Map algorithms and AI heuristics differ
from Python. Use a saved game to transfer an existing map across editions.
A matching seed alone does not ensure the same geography. The interface,
playback effects and reports also differ. Old save migrations and malformed
file validation have less coverage than in Python. Native builds currently
use POSIX file operations. Python packaging and releases remain separate.
