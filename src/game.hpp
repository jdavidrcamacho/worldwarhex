// Shared board model and rules for skirmishes, AI turns and saved games.

#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <functional>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace hexgame {
using std::array;
using std::string;
using std::vector;
using Path = std::filesystem::path;

// Map choices in menu order. Generation uses the selected index.
inline const vector<string> maps = {"Archipelago", "Asymmetrical",     "Bottleneck",    "Custom",
                                    "Fjords",      "Four continents",  "Inland sea",    "Lakes",
                                    "Land",        "Mediterranean",    "Pangaea",       "Random",
                                    "Ring",        "Three continents", "Two continents"};

// Board dimensions in columns and rows. The last three sizes support older saves.
inline const vector<std::pair<int, int>> sizes = {{28, 18}, {39, 25}, {56, 36}, {78, 50},
                                                  {20, 20}, {50, 50}, {80, 80}};

// Player colours offered by the roster editor.
inline const vector<string> colors = {"#d64545", "#ed8a35", "#edcf48", "#44b66c",
                                      "#348ce0", "#5545ac", "#b45bd6"};

// Victory identifiers stored in the save file.
inline const vector<string> modes = {"capital_conquest", "total_conquest",
                                     "territorial_domination"};

// Unit names in the same order as specs and the production selector.
inline const vector<string> kinds = {"infantry", "artillery", "tank", "transport", "destroyer"};

// Indices used by province stocks, terrain modifiers and unit orders. The panel
// displays resources in a different order.
inline const vector<string> resources = {"manpower", "food", "energy", "factories"},
                            features = {"", "Hills", "Forest", "Mountain", "River"},
                            orders = {"", "health", "attack", "defence", "conquer", "attack"};

// Controller choices. Each entry after human selects an AI personality.
inline const vector<string> styles = {"human", "balanced", "aggressive", "defensive", "industrial"};

// Production requirements, maximum combat stats and movement range for a unit kind.
struct Spec {
    int men, factories, hp, attack, defence, speed;
    const char *symbol;
};

// Base values shared by recruitment, recovery and unit rendering.
inline constexpr Spec specs[] = {{1000, 10, 100, 50, 100, 1, "X"},
                                 {300, 20, 60, 90, 20, 1, "●"},
                                 {500, 25, 120, 100, 60, 2, "⬭"},
                                 {500, 20, 100, 10, 30, 3, "T"},
                                 {300, 40, 120, 100, 80, 3, "DD"}};

// Throws std::runtime_error with msg if a validation check fails.
inline void require(bool ok, const string &msg = "Invalid game data") {
    if (!ok)
        throw std::runtime_error(msg);
}
// Returns the zero-based index of v or throws if the name is unknown.
inline int indexOf(const vector<string> &list, const string &v) {
    auto i = std::find(list.begin(), list.end(), v);
    require(i != list.end(), "Unknown value: " + v);
    return i - list.begin();
}
// One seat in turn order. The stable id links saves and events across renames.
struct Player {
    string id, name, color, style, city;
    string personality = "balanced";

    // Original capital tile, or -1 before placement. Captures can move the capital.
    int start = -1;
    bool out = false;

    // Cumulative production and combat statistics, including resources committed.
    int built = 0, kills = 0, lost = 0, men = 0, factories = 0;
};

// One unit occupies a tile. Serial numbers preserve roster and claim order
// when translating between the board and the ordered arrays in a save.
struct Unit {
    int serial = 0, claimSerial = 0;

    // An owner of -1 means no unit. Orders 1–3 recover stats, 4 claims land, 5
    // records combat and 6 marks a resolved claim. Zero means no order.
    int owner = -1, kind = 0, hp = 0, attack = 0, defence = 0, order = 0, moved = 0, deployed = 0,
        xp = 0;
    bool dug = false, renamed = false;
    string name;

    // Returns whether this unit can still take a decision in the given round.
    bool ready(int round) const {
        return owner >= 0 && !order && moved != round && deployed != round;
    }
};

// A hex stores province ownership separately from the unit occupying it.
struct Tile {
    double x = 0, y = 0;
    bool land = false, original = false, capital = false;

    // An owner of -1 means unclaimed. Legacy counts queued tanks priced under older
    // rules.
    int owner = -1, feature = 0, legacy = 0;
    string former;

    // Stock holds gross production capacity. Spent tracks upgrades this round.
    array<int, 4> stock{}, spent{};

    // Unit kinds waiting for completion, ready to deploy and already deployed. Near
    // contains adjacent tile indices.
    vector<int> pending, ready, built, near;
    Unit unit;
};

// A match log entry with player IDs and an empty other ID for solo events.
struct Event {
    int round;
    string actor, other, detail;
};

// Predicted attacker win probability and the fire and retaliation rules.
struct Battle {
    double chance;
    bool indirect, counter;
};

// One match shared by the human and computer controllers. Callers pass valid
// zero-based indices for players (p), tiles (i and j), resources (r) and unit kinds
// (k). Commands returning bool report whether the order was accepted.
struct Game {
    int serial = 0;

    // First opens each round and seat acts now. Winner is -2 during play, -1 for a
    // draw or the winning player index.
    int cols = 0, rows = 0, round = 1, first = 0, seat = 0, mode = 0, percent = 70, winner = -2,
        statsStart = 1;
    vector<Tile> tiles;
    vector<Player> players;
    vector<Event> history;
    std::mt19937_64 rng;

    // Replaces the board with an empty grid for a sizes index and links neighbours.
    void grid(int size);

    // Sets up a fresh game with two to six configured players. Uses indices into
    // maps and sizes, a seed and a Custom land percentage of 5–100. May play opening
    // AI turns. Throws on invalid settings or failed capital placement.
    void generate(int type, int size, unsigned long long seed, int landPercent);

    // Draws an integer from the inclusive interval [lo, hi] using the match
    // generator.
    int dice(int lo, int hi) { return std::uniform_int_distribution<int>(lo, hi)(rng); }

    // Draws a uniform value in [0, 1) from the match generator.
    double random() { return std::generate_canonical<double, 53>(rng); }

    // Counts land tiles controlled by p, regardless of occupying units.
    int land(int p) const;

    // Upper bound on production capacity even when more provinces are held.
    static constexpr int maxUnits = 50;

    // Returns the current roster limit of one slot per province up to maxUnits.
    int unitLimit(int p) const { return std::min(maxUnits, land(p)); }

    // Returns remaining production slots, clamped to zero after territory losses.
    int freeSlots(int p) const { return std::max(0, unitLimit(p) - count(p)); }

    // Counts deployed units and both pending and ready production for p.
    int count(int p) const;

    // Returns the number of province upgrades p has left this round.
    int budget(int p) const;

    // Returns the increase possible for resource r at i. A nonpositive result blocks
    // the upgrade.
    int improvement(int i, int r) const;

    // Raises resource r at i and consumes one upgrade from the active player's
    // budget.
    bool improve(int i, int r);

    // Queues kind k at i if capacity, resources and coastal access permit it.
    bool produce(int i, int k);

    // Places a ready unit from i on adjacent empty tile j with compatible terrain.
    // It cannot act until the next round.
    bool deploy(int i, int j, int k);

    // Rates supply for the occupant or, on an empty tile, the active player. Levels
    // 0–3 mean isolated, adjacent, friendly and capital respectively.
    int supply(int i) const;

    // Returns whether the active player has an actionable unit at i for Next unit.
    bool available(int i) const;

    // Queues repair (1), resupply (2) or entrenchment (3) for the unit at i.
    bool recover(int i, int order);

    // Reserves the occupant's decision to capture land at round end if it survives.
    bool claim(int i);

    // Clears the unit and its orders at i and records a loss if occupied.
    void remove(int i);

    // Lists attack targets or movement destinations for the occupant of i. Also
    // works for opponents when building the threat overlay.
    vector<int> targets(int i, bool attacking) const;

    // Moves the active player's unit to j. A transport landing on land becomes
    // infantry.
    bool move(int i, int j);

    // Estimates combat for an occupied source and legal target without rolling dice.
    Battle preview(int i, int j) const;

    // Resolves damage and losses immediately. Success means combat occurred,
    // regardless of who won.
    bool attack(int i, int j);

    // Appends a log entry for p and optional opponent q (-1 for none). Keeps the
    // most recent 500 entries.
    void event(int p, int q, string text);

    // Settles claims and victory, then completes production and resets orders if
    // play continues.
    void resolve();

    // Plays the active AI seat. The optional synchronous callback receives (-1, -1)
    // before unit orders and tile pairs for displayed actions.
    void computer(const std::function<void(int, int)> &show);

    // Ends the current turn, running computer seats until a human can act or the
    // game ends. With no active humans, plays a spectator round. Forwards show to
    // computer().
    void next(const std::function<void(int, int)> &show = {});

    // Returns whether a human can issue orders for the active seat.
    bool human() const {
        return winner == -2 && !players[seat].out && players[seat].style == "human";
    }

    // Atomically replaces path with a version 7 JSON snapshot. Throws on failure.
    // The parent directory must exist.
    void save(const Path &path) const;

    // Reads and validates a version 6 or 7 snapshot. Throws if the file cannot be
    // read or contains invalid game data.
    static Game load(const Path &path);
};

// Tests membership in an unordered list of indices.
inline bool has(const vector<int> &a, int v) {
    return std::find(a.begin(), a.end(), v) != a.end();
}
// Returns straight-line distance between tile centres in hex radii.
inline double distance(const Tile &a, const Tile &b) {
    return std::hypot(a.x - b.x, a.y - b.y);
}
} // namespace hexgame
