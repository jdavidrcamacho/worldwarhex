// Province capacity, unit orders, combat and end-of-round settlement.

#include "game.hpp"
#include <numeric>
#include <queue>
namespace hexgame {
using namespace std;
int Game::land(int p) const {
    return count_if(tiles.begin(), tiles.end(), [=](auto &t) { return t.land && t.owner == p; });
}
int Game::count(int p) const {
    int n = 0;
    for (auto &t : tiles) {
        n += t.unit.owner == p;
        if (t.owner == p)
            n += t.pending.size() + t.ready.size();
    }
    return n;
}
int Game::budget(int p) const {
    int n = 10;
    for (auto &t : tiles)
        if (t.owner == p)
            n -= accumulate(t.spent.begin(), t.spent.end(), 0);
    return n;
}
int Game::improvement(int i, int r) const {
    auto &t = tiles.at(i);
    if (winner != -2 || t.owner != seat || t.spent.at(r) || budget(seat) <= 0)
        return 0;
    int caps[] = {t.stock[1], 5000, 10000, t.stock[2] / 100}, step[] = {100, 100, 200, 2};
    return min(step[r], caps[r] - t.stock[r]);
}
bool Game::improve(int i, int r) {
    int amount = improvement(i, r);
    if (amount <= 0)
        return false;
    auto &t = tiles.at(i);
    t.stock[r] += amount;
    t.spent[r] = 1;
    return true;
}
bool Game::produce(int i, int k) {
    auto &t = tiles.at(i);
    if (winner != -2 || t.owner != seat || k < 0 || k >= 5)
        return false;
    if (k >= 3 && none_of(t.near.begin(), t.near.end(), [&](int j) { return !tiles[j].land; }))
        return false;
    // Pending units reserve capacity until settlement. Older tanks cost 15
    // additional factories each.
    int m = t.stock[0], f = t.stock[3] - 15 * t.legacy;
    for (int a : t.pending) {
        m -= specs[a].men;
        f -= specs[a].factories;
    }
    if (m < specs[k].men || f < specs[k].factories || freeSlots(seat) == 0)
        return false;
    players[seat].men += specs[k].men;
    players[seat].factories += specs[k].factories;
    t.pending.push_back(k);
    return true;
}
bool Game::deploy(int i, int j, int k) {
    auto &t = tiles.at(i);
    auto &d = tiles.at(j);
    if (winner != -2 || t.owner != seat || !has(t.near, j) || !has(t.ready, k) ||
        d.land != (k < 3) || d.unit.owner >= 0)
        return false;
    auto &u = d.unit;
    u.serial = ++serial;
    u.owner = seat;
    u.kind = k;
    u.hp = specs[k].hp;
    u.attack = specs[k].attack;
    u.defence = d.land ? 0 : specs[k].defence;
    u.deployed = round;
    t.ready.erase(find(t.ready.begin(), t.ready.end(), k));
    t.built.push_back(k);
    return true;
}
int Game::supply(int i) const {
    auto &t = tiles.at(i);
    int p = t.unit.owner >= 0 ? t.unit.owner : seat;
    if (t.owner == p)
        return t.capital ? 3 : 2;
    for (int j : t.near)
        if (tiles[j].owner == p)
            return 1;
    return 0;
}
bool Game::available(int i) const {
    auto &t = tiles.at(i);
    auto &u = t.unit;
    if (winner != -2 || u.owner != seat || !u.ready(round))
        return false;
    auto s = specs[u.kind];
    return (t.land && (t.owner != seat || u.defence < s.defence)) ||
           ((u.hp < s.hp || u.attack < s.attack) && supply(i)) || !targets(i, false).empty() ||
           !targets(i, true).empty();
}
bool Game::recover(int i, int order) {
    auto &u = tiles.at(i).unit;
    if (winner != -2 || u.owner != seat || !u.ready(round))
        return false;
    auto s = specs[u.kind];
    if (order == 3 ? u.kind >= 3 || u.defence >= s.defence
                   : !supply(i) || (order == 1 ? u.hp >= s.hp : order != 2 || u.attack >= s.attack))
        return false;
    u.order = order;
    return true;
}
bool Game::claim(int i) {
    auto &t = tiles.at(i);
    auto &u = t.unit;
    if (winner != -2 || u.owner != seat || !u.ready(round) || !t.land || t.owner == seat)
        return false;
    u.order = 4;
    u.claimSerial = ++serial;
    return true;
}
void Game::remove(int i) {
    auto &u = tiles.at(i).unit;
    if (u.owner >= 0) {
        players[u.owner].lost++;
        u = Unit{};
    }
}
vector<int> Game::targets(int i, bool attacking) const {
    auto &u = tiles.at(i).unit;
    vector<int> result;
    if (winner != -2 || !u.ready(round) || (attacking && !u.attack))
        return result;
    bool ship = u.kind >= 3;
    // Search in increasing distance. Normal movement stops at occupied or rough
    // tiles. The extra firing pass can cross these obstacles and coastlines.
    auto walk = [&](int range, bool fire) {
        queue<pair<int, int>> q;
        q.push({i, 0});
        set<int> seen{i};
        while (!q.empty()) {
            auto [x, d] = q.front();
            q.pop();
            for (int j : tiles[x].near) {
                auto &t = tiles[j];
                if (!seen.insert(j).second)
                    continue;
                bool same = t.land == tiles[i].land;
                if (!fire && !same) {
                    if (!attacking && u.kind == 3 && !d && t.unit.owner < 0)
                        result.push_back(j);
                    continue;
                }
                if (attacking) {
                    if (t.unit.owner >= 0 && t.unit.owner != u.owner &&
                        (!fire || !ship || t.land) && !has(result, j))
                        result.push_back(j);
                } else if (t.unit.owner < 0)
                    result.push_back(j);
                if (d + 1 < range && (fire || (t.unit.owner < 0 && !t.feature)))
                    q.push({j, d + 1});
            }
        }
    };
    walk(attacking && !ship ? 1 : specs[u.kind].speed, false);
    if (attacking && (u.kind == 1 || u.kind == 4))
        walk(2, true);
    return result;
}
bool Game::move(int i, int j) {
    auto &u = tiles.at(i).unit;
    if (u.owner != seat || !has(targets(i, false), j))
        return false;
    if (u.kind == 3 && tiles[j].land) {
        u.kind = 0;
        u.attack += 40;
        u.defence = 0;
    } else
        u.defence = max(0, u.defence - specs[u.kind].defence / 2);
    u.moved = round;
    u.dug = false;
    tiles[j].unit = u;
    u = Unit{};
    return true;
}
Battle Game::preview(int i, int j) const {
    auto &s = tiles.at(i);
    auto &t = tiles.at(j);
    auto &a = s.unit;
    auto &b = t.unit;
    // Neutral and enemy land reduce defence by 5% and 10%. Attack uses half that
    // penalty.
    auto penalty = [](auto &tile) {
        return !tile.land || tile.owner == tile.unit.owner ? 0 : tile.owner < 0 ? 5 : 10;
    };
    int infantry[] = {0, 5, 10, 15, -10}, tank[] = {10, -5, -15, -30, -20};
    int cover[][5] = {{0, 5, 10, 15, 0}, {0, 10, 5, 5, 0}, {0, 5, 5, 0, 0}};
    int flank[] = {0, 0, 5, 10, 15, 20, 30}, enemies = 0;
    for (int k : t.near)
        enemies += tiles[k].unit.owner >= 0 && tiles[k].unit.owner != b.owner;
    double atk = a.attack * (1 - penalty(s) / 200.) *
                 (1 + (a.kind == 0   ? infantry[t.feature]
                       : a.kind == 2 ? tank[t.feature]
                                     : 0) /
                          100.);
    double def =
        (b.defence * (1 - penalty(t) / 100.) + (b.kind < 3 ? cover[b.kind][t.feature] : 0)) *
        (1 - flank[enemies] / 100.);
    double x = pow(5 * atk + 3 * a.hp + 2 * a.defence, 3) * (100 + 5 * a.xp),
           y = pow(5 * def + 3 * b.hp + 2 * b.attack, 3) * (100 + 5 * b.xp);
    bool gun = a.kind == 1 || a.kind == 4;
    bool indirect = gun && (s.land || t.land) && (!has(s.near, j) || s.land != t.land);
    return {x / (x + y), indirect, !indirect && (!gun || b.kind == 1 || b.kind == 4)};
}
bool Game::attack(int i, int j) {
    auto &a = tiles.at(i).unit;
    if (a.owner != seat || !has(targets(i, true), j))
        return false;
    auto &b = tiles[j].unit;
    auto p = preview(i, j);
    double roll = random();
    bool won = roll < p.chance;
    // Rescale the winning or losing interval to [0, 1) so the same roll can select a
    // damage pair independently of the odds.
    double fraction = won ? roll / p.chance : (roll - p.chance) / (1 - p.chance);
    bool sink = won && a.kind == 4 && b.kind == 3;
    int range = sink ? 40 : 11, pair = min(11 * range - 1, int(fraction * 11 * range)),
        light = 5 + pair / range, heavy = (sink ? 80 : 30) + pair % range;
    int dealt = p.indirect ? (b.dug ? (won ? 4 : 1) : (won ? 20 : 5)) : (won ? heavy : light);
    int taken = p.counter ? (won ? light : heavy) : 0;
    event(seat, b.owner,
          "attacked hex " + to_string(j + 1) + " · dealt " + to_string(min(b.hp, dealt)) +
              " / took " + to_string(min(a.hp, taken)));
    a.order = 5;
    a.attack = max(0, a.attack - (p.indirect ? 20 : 10));
    a.hp -= taken;
    b.hp -= dealt;
    a.xp = min(10, a.xp + 1);
    b.xp = min(10, b.xp + 1);
    if (a.hp <= 0) {
        players[b.owner].kills++;
        remove(i);
    }
    if (b.hp <= 0) {
        players[seat].kills++;
        remove(j);
    }
    return true;
}
void Game::event(int p, int q, string text) {
    history.push_back({round, players[p].id, q >= 0 ? players[q].id : "", text});
    if (history.size() > 500)
        history.erase(history.begin());
}

void Game::resolve() {
    if (winner != -2)
        return;
    // Apply all claims before evaluating elimination. Two players can lose their
    // capitals in the same round.
    set<int> lost;
    int total = 0;
    for (int i = 0; i < int(tiles.size()); i++) {
        auto &t = tiles[i];
        total += t.land;
        if (t.unit.order != 4)
            continue;
        event(t.unit.owner, t.owner, "captured hex " + to_string(i + 1));
        if (t.capital) {
            lost.insert(t.owner);
            t.former = players[t.owner].city;
            t.capital = false;
        }
        t.owner = t.unit.owner;
        t.pending.clear();
        t.ready.clear();
        t.built.clear();
        t.legacy = 0;
        t.spent = {};
        t.unit.order = 6;
    }
    int survivors = 0, last = -1;
    for (int p = 0; p < int(players.size()); p++) {
        auto &pl = players[p];
        if (pl.out)
            continue;
        int territory = land(p);
        if (!territory || (!mode && lost.count(p))) {
            pl.out = true;
            for (int i = 0; i < int(tiles.size()); i++) {
                auto &t = tiles[i];
                if (t.unit.owner == p)
                    remove(i);
                if (t.owner == p) {
                    t.owner = -1;
                    t.capital = false;
                    t.pending.clear();
                    t.ready.clear();
                    t.built.clear();
                    t.spent = {};
                    t.legacy = 0;
                }
            }
            continue;
        }
        // Choose the remaining province with the most manpower, breaking
        // ties by factory count.
        if (lost.count(p)) {
            int best = -1;
            for (int i = 0; i < int(tiles.size()); i++) {
                auto &t = tiles[i];
                if (t.owner != p)
                    continue;
                if (best < 0 ||
                    tie(t.stock[0], t.stock[3]) > tie(tiles[best].stock[0], tiles[best].stock[3]))
                    best = i;
            }
            auto &t = tiles[best];
            t.capital = true;
            pl.city = t.former.empty() ? "Fort " + to_string(best + 1) : t.former;
            t.former.clear();
            event(p, -1, "relocated capital to " + pl.city);
        }
        survivors++;
        last = p;
        if (mode == 2 && territory * 100 >= percent * total)
            winner = p;
    }
    if (mode != 2 && survivors <= 1)
        winner = last;
    if (winner != -2)
        return;
    for (int i = 0; i < int(tiles.size()); i++) {
        auto &t = tiles[i];
        if (t.owner >= 0)
            players[t.owner].built += t.pending.size();
        t.ready.insert(t.ready.end(), t.pending.begin(), t.pending.end());
        t.pending.clear();
        t.legacy = 0;
        t.spent = {};
        auto &u = t.unit;
        if (u.owner < 0)
            continue;
        auto s = specs[u.kind];
        int level = supply(i);
        bool rest = u.ready(round);
        if (level) {
            u.hp = min(s.hp, u.hp + (u.order == 1 ? 10 * level : rest ? 5 : 0));
            u.attack = min(s.attack, u.attack + (u.order == 2 ? 10 * (level + 1) : rest ? 5 : 0));
        }
        int gain = u.order == 3 ? (u.dug ? 15 : 10) * (u.kind == 0 ? 2 : 1) : rest ? 5 : 0;
        if (!t.land && u.moved != round)
            gain = 10;
        u.defence = min(s.defence, u.defence + gain);
        u.dug = u.order == 3;
        u.order = 0;
        u.renamed = false;
    }
    round++;
}
} // namespace hexgame
