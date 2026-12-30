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
inline const vector<string> maps = {"Archipelago", "Asymmetrical",     "Bottleneck",    "Custom",
                                    "Fjords",      "Four continents",  "Inland sea",    "Lakes",
                                    "Land",        "Mediterranean",    "Pangaea",       "Random",
                                    "Ring",        "Three continents", "Two continents"};
inline const vector<std::pair<int, int>> sizes = {{28, 18}, {39, 25}, {56, 36}, {78, 50},
                                                  {20, 20}, {50, 50}, {80, 80}};
inline const vector<string> colors = {"#d64545", "#ed8a35", "#edcf48", "#44b66c",
                                      "#348ce0", "#5545ac", "#b45bd6"};
inline const vector<string> modes = {"capital_conquest", "total_conquest",
                                     "territorial_domination"};
inline const vector<string> kinds = {"infantry", "artillery", "tank", "transport", "destroyer"};
inline const vector<string> resources = {"manpower", "food", "energy", "factories"},
                            features = {"", "Hills", "Forest", "Mountain", "River"},
                            orders = {"", "health", "attack", "defence", "conquer", "attack"};
inline const vector<string> styles = {"human", "balanced", "aggressive", "defensive", "industrial"};
struct Spec {
    int men, factories, hp, attack, defence, speed;
    const char *symbol;
};
inline constexpr Spec specs[] = {{1000, 10, 100, 50, 100, 1, "X"},
                                 {300, 20, 60, 90, 20, 1, "●"},
                                 {500, 25, 120, 100, 60, 2, "⬭"},
                                 {500, 20, 100, 10, 30, 3, "T"},
                                 {300, 40, 120, 100, 80, 3, "DD"}};
inline void require(bool ok, const string &msg = "Invalid game data") {
    if (!ok)
        throw std::runtime_error(msg);
}
inline int indexOf(const vector<string> &list, const string &v) {
    auto i = std::find(list.begin(), list.end(), v);
    require(i != list.end(), "Unknown value: " + v);
    return i - list.begin();
}
struct Player {
    string id, name, color, style, city;
    string personality = "balanced";
    int start = -1;
    bool out = false;
    int built = 0, kills = 0, lost = 0, men = 0, factories = 0;
};
// One unit occupies a tile. Serial numbers preserve roster and claim order
// when translating between the board and the ordered arrays in a save.
struct Unit {
    int serial = 0, claimSerial = 0;

    int owner = -1, kind = 0, hp = 0, attack = 0, defence = 0, order = 0, moved = 0, deployed = 0,
        xp = 0;
    bool dug = false, renamed = false;
    string name;
    bool ready(int round) const {
        return owner >= 0 && !order && moved != round && deployed != round;
    }
};
struct Tile {
    double x = 0, y = 0;
    bool land = false, original = false, capital = false;
    int owner = -1, feature = 0, legacy = 0;
    string former;
    array<int, 4> stock{}, spent{};
    vector<int> pending, ready, built, near;
    Unit unit;
};
struct Event {
    int round;
    string actor, other, detail;
};
struct Battle {
    double chance;
    bool indirect, counter;
};
struct Game {
    int serial = 0;
    int cols = 0, rows = 0, round = 1, first = 0, seat = 0, mode = 0, percent = 70, winner = -2,
        statsStart = 1;
    vector<Tile> tiles;
    vector<Player> players;
    vector<Event> history;
    std::mt19937_64 rng;
    void grid(int size);
    void generate(int type, int size, unsigned long long seed, int landPercent);
    int dice(int lo, int hi) { return std::uniform_int_distribution<int>(lo, hi)(rng); }
    double random() { return std::generate_canonical<double, 53>(rng); }
    int land(int p) const;
    static constexpr int maxUnits = 50;
    int unitLimit(int p) const { return std::min(maxUnits, land(p)); }
    int freeSlots(int p) const { return std::max(0, unitLimit(p) - count(p)); }
    int count(int p) const;
    int budget(int p) const;
    int improvement(int i, int r) const;
    bool improve(int i, int r);
    bool produce(int i, int k);
    bool deploy(int i, int j, int k);
    int supply(int i) const;
    bool available(int i) const;
    bool recover(int i, int order);
    bool claim(int i);
    void remove(int i);
    vector<int> targets(int i, bool attacking) const;
    bool move(int i, int j);
    Battle preview(int i, int j) const;
    bool attack(int i, int j);
    void event(int p, int q, string text);
    void resolve();
    void computer(const std::function<void(int, int)> &show);
    void next(const std::function<void(int, int)> &show = {});
    bool human() const {
        return winner == -2 && !players[seat].out && players[seat].style == "human";
    }
    void save(const Path &path) const;
    static Game load(const Path &path);
};
inline bool has(const vector<int> &a, int v) {
    return std::find(a.begin(), a.end(), v) != a.end();
}
inline double distance(const Tile &a, const Tile &b) {
    return std::hypot(a.x - b.x, a.y - b.y);
}
} // namespace hexgame
