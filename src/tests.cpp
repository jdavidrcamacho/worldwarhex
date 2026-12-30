// Engine regression tests and a command-line save round-trip check.

#include "game.hpp"
#include <cassert>
#include <iostream>
#include <unistd.h>
using namespace hexgame;
using namespace std;
// Creates an unplaced roster of human players or alternating AI personalities.
Game match(int n = 2, bool ai = false) {
    Game g;
    for (int p = 0; p < n; p++) {
        Player pl;
        pl.name = "Player " + to_string(p + 1);
        pl.color = colors[p];
        pl.style = ai ? styles[1 + p % 4] : "human";
        g.players.push_back(pl);
    }
    return g;
}
// Runs the assertion suite with no arguments. With input and output paths, loads the
// first save and writes it in the current format to the second.
int main(int argc, char **argv) {
    if (argc == 3) {
        Game::load(argv[1]).save(argv[2]);
        return 0;
    }
    auto path = filesystem::temp_directory_path() / ("wwh-native-" + to_string(getpid()) + ".json");
    for (int type = 0; type < int(maps.size()); type++)
        for (int size = 0; size < int(sizes.size()); size++) {
            auto g = match(6);
            g.generate(type, size, 42, 5);
            for (auto &p : g.players) {
                auto &t = g.tiles[p.start];
                assert(t.land && t.capital);
                for (auto &q : g.players)
                    if (q.id != p.id)
                        assert(distance(t, g.tiles[q.start]) >= sqrt(75.) - .001);
            }
            assert(g.tiles.size() == size_t(g.cols * g.rows));
        }
    auto g = match();
    g.generate(indexOf(maps, "Land"), 0, 2, 50);
    int p = g.seat, i = g.players[p].start;
    {
        // Give the player more land than the hard cap and enough resources for two
        // units. Only the last free slot should accept production.
        auto m = g;
        assert(m.unitLimit(p) == 1 && m.freeSlots(p) == 1);
        for (auto &t : m.tiles)
            if (t.land && t.owner < 0 && m.land(p) < 51)
                t.owner = p;
        assert(m.unitLimit(p) == 50);
        m.tiles[i].ready.assign(49, 0);
        m.tiles[i].stock = {2000, 2000, 2000, 20};
        assert(m.freeSlots(p) == 1 && m.produce(i, 0));
        assert(m.freeSlots(p) == 0 && !m.produce(i, 0));
        m.save(path);
        assert(Game::load(path).count(p) == 50);
    }
    assert(g.produce(i, 0));
    assert(!g.produce(i, 0));
    assert(!g.deploy(i, g.tiles[i].near[0], 0));
    g.next();
    g.next();
    int j = g.tiles[i].near[0];
    assert(g.deploy(i, j, 0));
    assert(g.tiles[j].unit.defence == 0 && !g.claim(j));
    g.next();
    g.next();
    assert(g.recover(j, 3) && !g.claim(j));
    g.next();
    g.next();
    assert(g.tiles[j].unit.defence == 20 && g.claim(j));
    g.save(path);
    auto copy = Game::load(path);
    copy.resolve();
    assert(copy.tiles[j].owner == p);
    // Sea landings, recovery, action locking and supply.
    {
        auto m = match();
        m.generate(indexOf(maps, "Pangaea"), 0, 42, 50);
        int water = -1, coast = -1;
        for (int a = 0; a < int(m.tiles.size()); a++)
            if (!m.tiles[a].land)
                for (int b : m.tiles[a].near)
                    if (m.tiles[b].land) {
                        water = a;
                        coast = b;
                    }
        assert(coast >= 0);
        auto &ship = m.tiles[water].unit;
        ship.kind = 3;
        ship.owner = m.seat;
        ship.hp = 82;
        ship.attack = 6;
        ship.defence = 20;
        assert(m.move(water, coast));
        auto &soldier = m.tiles[coast].unit;
        assert(soldier.kind == 0 && soldier.attack == 46 && soldier.hp == 82 && !soldier.defence &&
               !soldier.ready(m.round));
        m.resolve();
        assert(m.recover(coast, 3));
        assert(!m.recover(coast, 1));
        m.resolve();
        assert(soldier.defence == 20 && soldier.dug);
    }
    // Indirect attacks do not retaliate and use reduced damage against dug-in units.
    {
        auto m = match();
        m.generate(indexOf(maps, "Land"), 0, 23, 50);
        auto &a = m.tiles[20].unit;
        auto &b = m.tiles[22].unit;
        a.kind = 1;
        a.owner = m.seat;
        a.hp = 60;
        a.attack = 90;
        b.owner = 1 - a.owner;
        b.hp = 100;
        b.attack = 50;
        b.dug = true;
        assert(m.preview(20, 22).indirect && m.attack(20, 22));
        assert(a.hp == 60 && a.attack == 70 && (b.hp == 96 || b.hp == 99));
        assert(!m.attack(20, 22) && !m.move(20, 21) && !m.recover(20, 3));
    }
    // A full isolated AI must retain a way to leave its island.
    {
        auto m = match(2, true);
        m.generate(indexOf(maps, "Archipelago"), 0, 73, 50);
        auto &pl = m.players[m.seat];
        int port = -1;
        vector<int> island{pl.start};
        for (size_t k = 0; k < island.size(); k++) {
            int x = island[k];
            m.tiles[x].owner = m.seat;
            for (int y : m.tiles[x].near) {
                if (!m.tiles[y].land)
                    port = x;
                else if (!has(island, y))
                    island.push_back(y);
            }
        }
        int limit = min(Game::maxUnits, int(island.size()));
        m.tiles[port].stock = {1000, 1000, 3000, 30};
        m.tiles[pl.start].ready.assign(limit, 0);
        m.computer({});
        assert(has(m.tiles[port].pending, 3) && m.count(m.seat) == limit);
    }
    for (int mode = 0; mode < 3; mode++) {
        auto m = match();
        m.mode = mode;
        m.generate(8, 0, 45, 50);
        int enemy = 1 - m.seat;
        int home = m.players[enemy].start;
        auto &u = m.tiles[home].unit;
        u.owner = m.seat;
        u.hp = 100;
        u.attack = 50;
        if (mode)
            m.tiles[m.tiles[home].near[0]].owner = enemy;
        assert(m.claim(home));
        m.resolve();
        if (!mode)
            assert(m.winner == m.seat && m.players[enemy].out);
        else
            assert(!m.players[enemy].out && m.tiles[m.tiles[home].near[0]].capital);
    }
    for (int type = 0; type < int(maps.size()); type++) {
        auto sim = match(6, true);
        sim.mode = type % 3;
        sim.generate(type, 0, 72, 50);
        for (int turn = 0; turn < 30 && sim.winner == -2; turn++) {
            sim.next();
            for (int k = 0; k < 6; k++)
                assert(sim.count(k) <= Game::maxUnits);
        }
        sim.save(path);
        assert(Game::load(path).round == sim.round);
        if (argc == 2)
            sim.save(Path(argv[1]) / (to_string(type) + ".json"));
    }
    filesystem::remove(path);
    cout << "Native tests passed\n";
}
