// Computer production, tactical orders and turn progression between human seats.

#include "game.hpp"
#include <queue>
namespace hexgame {
using namespace std;
// Multi-source distances guide all divisions toward the nearest unclaimed frontier.
void Game::computer(const function<void(int, int)> &show) {
    int n = tiles.size();
    auto style = players[seat].style;
    vector<int> owned, army, dist(n, n), sea(n, n);
    queue<int> q;
    for (int i = 0; i < n; i++) {
        auto &t = tiles[i];
        if (t.owner == seat)
            owned.push_back(i);
        else if (t.land) {
            dist[i] = sea[i] = 0;
            q.push(i);
        }
        if (t.unit.owner == seat && t.unit.ready(round))
            army.push_back(i);
    }
    // Propagate distance from every unowned or hostile land tile at once. The second
    // pass follows sea routes so ships can approach a landing site.
    auto flood = [&](queue<int> pending, vector<int> &d, bool land) {
        while (!pending.empty()) {
            int i = pending.front();
            pending.pop();
            for (int j : tiles[i].near)
                if (tiles[j].land == land && d[j] > d[i] + 1) {
                    d[j] = d[i] + 1;
                    pending.push(j);
                }
        }
    };
    flood(q, dist, true);
    flood(q, sea, false);
    bool island = all_of(owned.begin(), owned.end(), [&](int i) { return dist[i] == n; });
    shuffle(owned.begin(), owned.end(), rng);
    // A coastal province can build ships if any neighbour is water.
    auto port = [&](int i) {
        for (int j : tiles[i].near)
            if (!tiles[j].land)
                return true;
        return false;
    };
    stable_sort(owned.begin(), owned.end(), [&](int i, int j) {
        return (island ? port(i) : tiles[i].capital) > (island ? port(j) : tiles[j].capital);
    });
    if (style == "industrial")
        for (int j = 0; j < min(3, int(owned.size())); j++) {
            improve(owned[j], 2);
            improve(owned[j], 3);
        }
    int slots = unitLimit(seat) - count(seat);
    array<int, 5> composition{};
    for (auto &t : tiles) {
        if (t.unit.owner == seat)
            composition[t.unit.kind]++;
        if (t.owner != seat)
            continue;
        for (int k : t.ready)
            composition[k]++;
        for (int k : t.pending)
            composition[k]++;
    }
    int remaining = budget(seat);
    for (int i : owned) {
        auto &t = tiles[i];
        if (remaining)
            for (int r : {1, 2, 0, 3})
                if (improve(i, r))
                    remaining--;
        auto ready = t.ready;
        for (int k : ready) {
            auto adj = t.near;
            stable_sort(adj.begin(), adj.end(),
                        [&](int a, int b) { return tiles[a].owner < tiles[b].owner; });
            for (int j : adj)
                if (deploy(i, j, k))
                    break;
        }
        // Free a single slot for the first transport only when the port can use it.
        if (island && slots == 0 && !composition[3] && port(i) && t.pending.empty() &&
            t.stock[0] >= 500 && t.stock[3] >= 20) {
            for (int j : owned) {
                auto &v = tiles[j];
                auto it = find_if(v.ready.begin(), v.ready.end(), [](int k) { return k < 3; });
                if (it != v.ready.end()) {
                    composition[*it]--;
                    v.ready.erase(it);
                    slots++;
                    break;
                }
                if (!v.capital && v.unit.owner == seat && v.unit.kind == 0 && v.unit.ready(round)) {
                    remove(j);
                    composition[0]--;
                    slots++;
                    break;
                }
            }
        }
        if (slots <= 0)
            continue;
        bool enemy = false, naval = false, defended = false;
        for (auto &v : tiles)
            if (v.unit.owner >= 0 && v.unit.owner != seat &&
                distance(t, v) <= 4 * sqrt(3.) + .001) {
                enemy = true;
                naval |= !v.land;
                defended |= v.unit.defence >= 60;
            }
        vector<int> choices = {0, 2, 1};
        int size = 1 + composition[0] + composition[1] + composition[2];
        int shares[] = {defended ? 55 : 60, defended ? 15 : 20, defended ? 30 : 20};
        // Rank shortages against the desired army mix after adding one unit. Give a
        // missing tank priority when enemies are nearby.
        auto priority = [&](int k) {
            int gap = shares[k] * size - 100 * composition[k];
            return make_pair(k == 2 && enemy && gap >= shares[k], gap);
        };
        stable_sort(choices.begin(), choices.end(),
                    [&](int a, int b) { return priority(a) > priority(b); });
        if (!enemy && island)
            choices = {3};
        else if (naval)
            choices.insert(choices.begin(), {4, 3});
        else if (!enemy && port(i) && dist[i] > 1)
            choices.insert(choices.begin(), 3);
        else
            choices.push_back(3);
        for (int k : choices) {
            if (k == 1 && composition[1] >= max(1, (composition[0] + composition[2]) / 3))
                continue;
            if (any_of(t.ready.begin(), t.ready.end(), [&](int a) { return (a < 3) == (k < 3); }))
                continue;
            if (produce(i, k)) {
                slots--;
                composition[k]++;
                break;
            }
        }
    }
    stable_sort(army.begin(), army.end(), [&](int a, int b) {
        // Let ranged units attack before other units change the available targets.
        auto rank = [&](int i) {
            auto &u = tiles[i].unit;
            return make_pair(u.kind == 1 || u.kind == 4, u.attack);
        };
        return rank(a) > rank(b);
    });
    if (show)
        show(-1, -1);
    for (int i : army) {
        auto &u = tiles[i].unit;
        if (!u.ready(round))
            continue;
        if (claim(i)) {
            if (show)
                show(i, i);
            continue;
        }
        auto moves = targets(i, false);
        if (!tiles[i].capital && (u.hp <= 40 || !u.attack)) {
            int refuge = -1, bestSupply = 0;
            for (int j : moves)
                if (tiles[j].land == tiles[i].land && supply(j) > bestSupply) {
                    bool safe = none_of(tiles[j].near.begin(), tiles[j].near.end(), [&](int k) {
                        return tiles[k].unit.owner >= 0 && tiles[k].unit.owner != seat;
                    });
                    if (safe) {
                        bestSupply = supply(j);
                        refuge = j;
                    }
                }
            if (refuge >= 0 && bestSupply > supply(i) && move(i, refuge)) {
                if (show)
                    show(i, refuge);
                continue;
            }
            if (recover(i, u.hp <= 40 ? 1 : 2))
                continue;
        }
        int best = -1;
        double chance = style == "aggressive" ? .48 : style == "defensive" ? .70 : .60;
        if (moves.empty() && u.hp > 40)
            chance = .30;
        for (int j : targets(i, true)) {
            auto p = preview(i, j);
            double weight = p.chance + (!p.counter ? .8 : 0) +
                            (tiles[j].capital && tiles[j].owner == seat ? 2 : 0);
            if (weight > chance) {
                best = j;
                chance = weight;
            }
        }
        if (best >= 0 && attack(i, best)) {
            if (show)
                show(i, best);
            continue;
        }
        if ((u.hp < specs[u.kind].hp / 2 && recover(i, 1)) || (!u.attack && recover(i, 2)))
            continue;
        auto &d = u.kind >= 3 ? sea : dist;
        double score = n + 1;
        if (tiles[i].capital && tiles[i].owner == seat &&
            composition[0] + composition[2] >= (style == "defensive"    ? 2
                                                : style == "aggressive" ? 6
                                                                        : 4)) {
            if (!recover(i, 1) && !recover(i, 2))
                recover(i, 3);
            continue;
        }
        for (int j : moves) {
            if (u.kind == 3 && tiles[j].land && tiles[j].owner == seat)
                continue;
            double val = d[j] + random() * .25;
            if (tiles[j].land && tiles[j].owner != seat)
                val -= 1;
            if (tiles[j].land && tiles[j].owner != seat) {
                val -= tiles[j].stock[3] / (style == "industrial" ? 2 : 4);
                if (tiles[j].capital)
                    val -= mode == 0 ? 12 : mode == 1 ? 8 : 6;
                else if (tiles[j].owner >= 0)
                    val -= 6;
                else if (mode == 2)
                    val -= 5;
            }
            if (val < score) {
                score = val;
                best = j;
            }
        }
        if (best >= 0 && move(i, best)) {
            if (show)
                show(i, best);
        } else if (!recover(i, 1) && !recover(i, 2))
            recover(i, 3);
    }
}
void Game::next(const function<void(int, int)> &show) {
    if (winner != -2)
        return;
    int n = players.size();
    // Without a surviving human there is no seat to stop at. Advance exactly one
    // full round for each spectator request.
    bool watch = none_of(players.begin(), players.end(),
                         [](auto &p) { return !p.out && p.style == "human"; });
    if (watch) {
        for (int k = 0; k < n; k++) {
            seat = (first + k) % n;
            if (!players[seat].out)
                computer(show);
        }
        resolve();
        seat = first;
        for (int j = 0; j < n; j++)
            if (players[j].style == "human") {
                seat = j;
                break;
            }
        return;
    }
    for (int k = 0; k < 2 * n; k++) {
        seat = (seat + 1) % n;
        if (seat == first) {
            resolve();
            if (winner != -2 || none_of(players.begin(), players.end(),
                                        [](auto &p) { return !p.out && p.style == "human"; })) {
                for (int j = 0; j < n; j++)
                    if (players[j].style == "human") {
                        seat = j;
                        break;
                    }
                return;
            }
        }
        if (players[seat].out)
            continue;
        if (human())
            return;
        computer(show);
    }
}
} // namespace hexgame
