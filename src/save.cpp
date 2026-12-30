// JSON snapshots, compatibility checks and atomic replacement of save files.

#include "game.hpp"
#include <fstream>
#include <nlohmann/json.hpp>
#include <unistd.h>
namespace hexgame {
using namespace std;
using J = nlohmann::json;
// Converts unit kind indices to stable save names while preserving queue order.
static J names(const vector<int> &queue) {
    J out = J::array();
    for (int k : queue)
        out.push_back(kinds.at(k));
    return out;
}
void Game::save(const Path &path) const {
    // Use stable player IDs in the file and JSON null for neutral ownership.
    auto id = [&](int p) -> J {
        if (p < 0)
            return nullptr;
        return players.at(p).id;
    };
    J d = {{"version", 7},
           {"round", round},
           {"first_seat", first},
           {"active_seat", seat},
           {"result", nullptr},
           {"victory_settings", {{"mode", modes.at(mode)}, {"territory_percent", percent}}}};
    for (auto key : {"players", "history", "provinces", "tiles", "units", "pending_conquests"})
        d[key] = J::array();
    if (winner != -2)
        d["result"] = {{"winner_id", id(winner)}, {"round_number", round}};
    d["statistics"]["start_round"] = statsStart ? J(statsStart) : J(nullptr);
    for (auto &p : players) {
        d["players"].push_back({{"name", p.name},
                                {"player_id", p.id},
                                {"color", p.color},
                                {"controller", p.style == "human" ? "human" : "computer"},
                                {"personality", p.style == "human" ? p.personality : p.style},
                                {"capital_name", p.city},
                                {"start", p.start},
                                {"eliminated", p.out}});
        d["statistics"]["players"].push_back({{"units_built", p.built},
                                              {"units_destroyed", p.kills},
                                              {"units_lost", p.lost},
                                              {"manpower_used", p.men},
                                              {"factories_used", p.factories}});
    }
    for (auto &e : history)
        d["history"].push_back({e.round, e.actor, e.other, e.detail});
    for (int i = 0; i < int(tiles.size()); i++) {
        auto &t = tiles[i];
        d["tiles"].push_back({{"x", t.x},
                              {"y", t.y},
                              {"terrain", t.land ? "Land" : "Sea"},
                              {"structure", t.original ? J("Capital City") : J(nullptr)},
                              {"feature", t.feature ? J(features[t.feature]) : J(nullptr)}});
        J v;
        if (t.land) {
            v = {{"owner_id", id(t.owner)},
                 {"capital_of", id(t.capital ? t.owner : -1)},
                 {"increases", J::array()},
                 {"production",
                  {{"pending", names(t.pending)},
                   {"ready", names(t.ready)},
                   {"deployed", names(t.built)}}}};
            if (t.legacy)
                v["production"]["legacy_tanks"] = t.legacy;
            if (!t.former.empty())
                v["former_city_name"] = t.former;
            for (int r = 0; r < 4; r++) {
                v["resources"][resources[r]] = t.stock[r];
                if (t.spent[r])
                    v["increases"].push_back(resources[r]);
            }
        }
        d["provinces"].push_back(v);
        auto &u = t.unit;
        if (u.owner < 0)
            continue;
        J used = J::array(), recovery = J::array();
        if (u.renamed)
            used.push_back("rename");
        if (u.order == 4 || u.order == 6) {
            used.push_back("conquer");
            if (winner == -2)
                d["pending_conquests"].push_back({i, id(u.owner)});
        }
        if (u.order == 5)
            used.push_back("attack");
        if (u.order > 0 && u.order < 4)
            recovery.push_back(orders[u.order]);
        d["units"].push_back({{"name", u.name},
                              {"kind", kinds[u.kind]},
                              {"controller", id(u.owner)},
                              {"tile_index", i},
                              {"health", u.hp},
                              {"attack", u.attack},
                              {"defence", u.defence},
                              {"last_moved_round", u.moved},
                              {"deployed_round", u.deployed},
                              {"experience", u.xp},
                              {"entrenched", u.dug},
                              {"used_actions", used},
                              {"recovery", recovery}});
    }
    // Board traversal groups units by tile. Restore recruitment and conquest order
    // before writing the two ordered arrays.
    auto &units = d["units"];
    stable_sort(units.begin(), units.end(), [&](const J &a, const J &b) {
        return tiles[a.at("tile_index").get<int>()].unit.serial <
               tiles[b.at("tile_index").get<int>()].unit.serial;
    });
    auto &claims = d["pending_conquests"];
    stable_sort(claims.begin(), claims.end(), [&](const J &a, const J &b) {
        return tiles[a.at(0).get<int>()].unit.claimSerial <
               tiles[b.at(0).get<int>()].unit.claimSerial;
    });
    // Publish a complete snapshot only after the temporary file closes successfully.
    auto data = d.dump();
    string temp = path.string() + ".XXXXXX";
    int fd = mkstemp(temp.data());
    require(fd >= 0, "Cannot create save file");
    size_t pos = 0;
    while (pos < data.size()) {
        auto n = write(fd, data.data() + pos, data.size() - pos);
        if (n <= 0)
            break;
        pos += n;
    }
    if (close(fd) || pos != data.size() || rename(temp.c_str(), path.c_str())) {
        unlink(temp.c_str());
        throw runtime_error("Could not write save");
    }
}
Game Game::load(const Path &path) {
    require(filesystem::file_size(path) < 32 * 1024 * 1024, "Save too large");
    ifstream in(path);
    const J d = J::parse(in);
    Game g;
    int ver = d.at("version");
    require(ver == 6 || ver == 7, "Unsupported save version");
    // The file identifies the board by tile count. Rebuild adjacency locally before
    // reading province and unit records.
    int size = 0;
    while (size < int(sizes.size()) &&
           sizes[size].first * sizes[size].second != int(d.at("tiles").size()))
        size++;
    require(size < int(sizes.size()));
    g.grid(size);
    require(d.at("provinces").size() == g.tiles.size());
    g.round = d.at("round");
    require(g.round >= 1 && g.round < 10000000);
    g.first = d.at("first_seat");
    g.seat = d.at("active_seat");
    if (ver == 7) {
        auto &s = d.at("victory_settings");
        g.mode = indexOf(modes, s.at("mode"));
        g.percent = s.at("territory_percent");
        require(g.percent >= 51 && g.percent <= 100);
    }
    vector<string> keys;
    set<int> starts;
    for (auto &v : d.at("players")) {
        Player p;
        p.id = v.at("player_id");
        p.name = v.at("name");
        p.color = v.at("color");
        p.city = v.at("capital_name");
        p.start = v.at("start");
        p.out = v.at("eliminated");
        require(p.start >= 0 && p.start < int(g.tiles.size()) && starts.insert(p.start).second);
        require(p.color.size() == 7 && p.color[0] == '#' &&
                p.color.find_first_not_of("0123456789abcdefABCDEF", 1) == string::npos);
        require(!p.name.empty() && p.name.size() <= 128 && p.city.size() <= 160 &&
                find(keys.begin(), keys.end(), p.id) == keys.end());
        p.personality = v.value("personality", "balanced");
        require(indexOf(styles, p.personality) > 0);
        require(v.at("controller") == "human" || v.at("controller") == "computer");
        p.style = v.at("controller") == "human" ? "human" : p.personality;
        keys.push_back(p.id);
        g.players.push_back(p);
    }
    int n = keys.size();
    require(n >= 2 && n <= 6 && g.seat >= 0 && g.seat < n && g.first >= 0 && g.first < n);
    // Resolve saved IDs to current seat indices. Reject references to unknown
    // players.
    auto owner = [&](const J &key) { return key.is_null() ? -1 : indexOf(keys, key); };
    if (d.contains("statistics")) {
        auto &s = d.at("statistics");
        g.statsStart = s.at("start_round").is_null() ? 0 : s.at("start_round").get<int>();
        for (int k = 0; k < n; k++) {
            auto &v = s.at("players").at(k);
            auto &p = g.players[k];
            p.built = v.at("units_built");
            p.kills = v.at("units_destroyed");
            p.lost = v.at("units_lost");
            p.men = v.at("manpower_used");
            p.factories = v.at("factories_used");
            for (int x : {p.built, p.kills, p.lost, p.men, p.factories})
                require(x >= 0 && x < 2000000000);
        }
    }
    set<int> capitals;
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto &t = g.tiles[i];
        auto &v = d.at("tiles").at(i);
        auto &p = d.at("provinces").at(i);
        require(v.at("x") == t.x && v.at("y") == t.y);
        t.land = v.at("terrain") == "Land";
        t.original = v.at("structure") == "Capital City";
        require(t.original == bool(starts.count(i)) && (!t.original || t.land));
        if (!v.at("feature").is_null())
            t.feature = indexOf(features, v.at("feature"));
        if (!t.land) {
            require(p.is_null() && v.at("terrain") == "Sea");
            continue;
        }
        t.owner = owner(p.at("owner_id"));
        require(t.owner < 0 || !g.players[t.owner].out);
        t.capital = ver == 7 ? !p.at("capital_of").is_null()
                             : t.original && t.owner >= 0 && g.players[t.owner].start == i;
        if (t.capital)
            require(t.owner >= 0 && capitals.insert(t.owner).second &&
                    (ver == 6 || owner(p.at("capital_of")) == t.owner));
        t.former = p.value("former_city_name", "");
        for (int r = 0; r < 4; r++) {
            int x = p.at("resources").at(resources[r]);
            require(x >= 0 && x <= (r == 2 ? 10000 : r == 3 ? 100 : 5000));
            t.stock[r] = x;
        }
        require(t.stock[0] <= t.stock[1] && t.stock[3] * 100 <= t.stock[2]);
        for (auto &r : p.at("increases"))
            t.spent[indexOf(resources, r)] = 1;
        auto &q = p.at("production");
        t.legacy = q.value("legacy_tanks", 0);
        require(t.legacy >= 0 && t.legacy <= maxUnits);
        for (auto &k : q.at("pending"))
            t.pending.push_back(indexOf(kinds, k));
        for (auto &k : q.at("ready"))
            t.ready.push_back(indexOf(kinds, k));
        for (auto &k : q.at("deployed"))
            t.built.push_back(indexOf(kinds, k));
        require(t.owner >= 0 || (t.pending.empty() && t.ready.empty() && t.built.empty()));
        require(t.legacy <=
                count_if(t.pending.begin(), t.pending.end(), [](int kind) { return kind == 2; }));
        int manpower = t.stock[0], factories = t.stock[3] - 15 * t.legacy;
        for (int k : t.pending) {
            manpower -= specs[k].men;
            factories -= specs[k].factories;
        }
        require(manpower >= 0 && factories >= 0);
    }
    for (auto &v : d.at("units")) {
        auto &t = g.tiles.at(v.at("tile_index").get<int>());
        auto &u = t.unit;
        require(u.owner < 0);
        u.serial = ++g.serial;
        u.kind = indexOf(kinds, v.at("kind"));
        u.owner = owner(v.at("controller"));
        u.name = v.value("name", "");
        u.hp = v.at("health");
        u.attack = v.at("attack");
        u.defence = v.at("defence");
        u.xp = v.value("experience", 0);
        u.moved = v.at("last_moved_round");
        u.deployed = v.value("deployed_round", 0);
        u.dug = v.value("entrenched", false);
        require(u.moved >= 0 && u.moved <= g.round && u.deployed >= 0 && u.deployed <= g.round &&
                (!u.dug || t.land));
        auto s = specs[u.kind];
        require(u.owner >= 0 && !g.players[u.owner].out && t.land == (u.kind < 3) && u.hp > 0 &&
                u.hp <= s.hp && u.attack >= 0 && u.attack <= s.attack && u.defence >= 0 &&
                u.defence <= s.defence && u.xp >= 0 && u.xp <= 10);
        for (auto &r : v.at("recovery")) {
            int order = indexOf(orders, r);
            require(order >= 1 && order <= 3 && (order != 3 || t.land));
            if (!u.order && u.ready(g.round))
                u.order = order;
        }
        for (auto &a : v.at("used_actions")) {
            if (a == "rename")
                u.renamed = true;
            else if (a == "conquer")
                u.order = 4;
            else {
                require(a == "attack" || a == "deploy");
                u.order = 5;
            }
        }
    }
    for (int p = 0; p < n; p++)
        require(bool(capitals.count(p)) != g.players[p].out && g.count(p) <= maxUnits &&
                g.budget(p) >= 0);
    if (!d.at("result").is_null())
        g.winner = owner(d.at("result").at("winner_id"));
    set<int> claims;
    for (auto &v : d.at("pending_conquests")) {
        int i = v.at(0);
        auto &t = g.tiles.at(i);
        t.unit.claimSerial = ++g.serial;
        require(claims.insert(i).second && t.land && t.unit.order == 4 &&
                t.unit.owner == owner(v.at(1)) && t.owner != t.unit.owner && g.winner == -2);
    }
    for (int i = 0; i < int(g.tiles.size()); i++)
        if (g.tiles[i].unit.order == 4)
            require(g.winner != -2 || claims.count(i));
    int survivors = 0, last = -1, expected = -2,
        total = count_if(g.tiles.begin(), g.tiles.end(), [](auto &t) { return t.land; });
    for (int p = 0; p < n; p++)
        if (!g.players[p].out) {
            survivors++;
            last = p;
            if (g.mode == 2 && g.land(p) * 100 >= total * g.percent)
                expected = p;
        }
    if (g.mode != 2 && survivors <= 1)
        expected = last;
    require(expected == g.winner, "Inconsistent victory result");
    if (d.contains("history"))
        for (auto &e : d.at("history"))
            g.history.push_back({e.at(0), e.at(1), e.at(2), e.at(3)});
    g.rng.seed(random_device{}());
    return g;
}
} // namespace hexgame
