// Match controls, order targeting, AI playback and turn checkpoints.

#include "app.hpp"
namespace hexgame {
using namespace std;
void App::start() {
    nextAllowed = {};
    timeline.clear();
    record();
    zoom = 1;
    pan = {};
    selected = -1;
    action.clear();
    mini = false;
    layer = 0;
    show(Page::Match);
}
bool App::canAdvance() const {
    return g.winner == -2 && chrono::steady_clock::now() >= nextAllowed;
}
void App::requestAdvance() {
    if (!canAdvance())
        return;
    nextAllowed = chrono::steady_clock::now() + chrono::seconds(1);
    advance = true;
}
void App::next() {
    if (g.winner != -2)
        return;
    selected = -1;
    action.clear();
    // AI actions update the live board. Skipping suppresses display delays while the
    // engine finishes the same turn.
    bool skip = !animations;
    g.next([&](int from, int) {
        if (skip || from < 0)
            return;
        status = g.players[g.seat].name + "   ·   Esc to skip";
        dirty = true;
        render();
        sf::Clock clock;
        while (clock.getElapsedTime().asMilliseconds() < 180 / speed) {
            while (auto event = window.pollEvent()) {
                if (event->is<sf::Event::Closed>()) {
                    window.close();
                    skip = true;
                    return;
                }
                if (auto r = event->getIf<sf::Event::Resized>()) {
                    resize(r->size);
                    skip = true;
                    return;
                }
                if (auto key = event->getIf<sf::Event::KeyPressed>();
                    key && key->code == sf::Keyboard::Key::Escape) {
                    skip = true;
                    return;
                }
            }
            sf::sleep(sf::milliseconds(5));
        }
    });
    record();
    // Keep checkpoints beside the manual save. Loading a checkpoint must not nest
    // autosaves directories or repeat the filename suffix.
    Path dir = file.parent_path();
    if (dir.filename() != "autosaves")
        dir /= "autosaves";
    filesystem::create_directories(dir);
    string stem = file.stem().string();
    if (!stem.ends_with(".autosave"))
        stem += ".autosave";
    g.save(dir / (stem + ".json"));
    status = "Checkpoint saved";
}
void App::cycle() {
    if (!g.human())
        return;
    for (int k = 1; k <= int(g.tiles.size()); k++) {
        int i = (selected + k) % g.tiles.size();
        if (g.available(i)) {
            action.clear();
            select(i, true);
            pan = {};
            pan = sf::Vector2f(width() / 2.f, h / 2.f + 31) - point(g.tiles[i]);
            return;
        }
    }
}
void App::match() {
    int p = g.seat, idle = 0;
    array<int, 4> sum{};
    array<bool, 4> can{};
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto &t = g.tiles[i];
        auto &u = t.unit;
        if (t.owner == p) {
            for (int r = 0; r < 4; r++)
                sum[r] += t.stock[r];
            for (int k : t.pending) {
                sum[0] -= specs[k].men;
                sum[3] -= specs[k].factories;
            }
            sum[3] -= 15 * t.legacy;
        }
        if (!g.human() || !g.available(i))
            continue;
        idle++;
        auto s = specs[u.kind];
        can[1] |= u.hp < s.hp && g.supply(i);
        can[2] |= u.attack < s.attack && g.supply(i);
        can[3] |= t.land && u.defence < s.defence;
    }
    string heading = "Round " + to_string(g.round) + "   " + g.players[p].name;
    if (g.winner != -2)
        heading = g.winner < 0 ? "Draw" : g.players[g.winner].name + " wins";
    label(heading, 8, 4, w - 390);
    label("Units  " + to_string(g.count(p)) + " / " + to_string(g.unitLimit(p)) +
              "     Free slots  " + to_string(g.freeSlots(p)),
          w - 385, 4, 246, 15);
    nextButton = button("Next round", w - 131, 3, 124, [this] { requestAdvance(); }, canAdvance());
    string stock;
    for (int r : {1, 2, 0, 3})
        stock += resources[r] + "  " + to_string(sum[r]) + "     ";
    label(stock, 8, 29, w - 12, 13);
    int cell = (w - 12) / 6;
    button("Next unit " + to_string(idle), 6, 53, cell - 4, [this] { cycle(); }, idle > 0);
    for (int r = 1; r <= 3; r++)
        button(
            vector<string>{"", "Repair all", "Resupply all", "Entrench all"}[r], 6 + cell * (4 - r),
            53, cell - 4,
            [this, r] {
                int done = 0;
                for (int i = 0; i < int(g.tiles.size()); i++)
                    done += g.recover(i, r);
                status = to_string(done) + " orders queued";
                action.clear();
            },
            can[r]);
    button("Statistics", 6 + cell * 4, 53, cell - 4, [this] { show(Page::Stats); });
    button("Settings", 6 + cell * 5, 53, cell - 4, [this] {
        back = page;
        show(Page::Settings);
    });
    combo({"Standard", "Political", "Terrain", "Supply", "Economic", "Military", "Infrastructure",
           "Threat"},
          layer, 6, 85, 136, true);
    label(action.empty()
              ? vector<string>{"Capital conquest", "Total conquest",
                               "Territorial domination  " + to_string(g.percent) + "%"}[g.mode]
              : action + "   ·   Select a highlighted hex or press Esc",
          154, 89, w - 160);
    int y = h - 51;
    button("-", 6, y, 36, [this] { zoom = max(1.f, zoom / 1.3f); });
    button("+", 46, y, 36, [this] { zoom = min(18.f, zoom * 1.3f); });
    button("Fit map", 86, y, 92, [this] {
        zoom = 1;
        pan = {};
    });
    button("Minimap", 182, y, 98, [this] { mini = !mini; });
    button("Save game", w - 222, y, 124, [this] { dialog(true); });
    button("Exit", w - 94, y, 88, [this] {
        ask("Leave this game and return to the menu?", [this] { show(Page::Home); });
    });
    if (selected >= 0) {
        panel();
        root = gui.getContainer();
    }
}
void App::panel() {
    auto side = tgui::ScrollablePanel::create({224, h - 172});
    side->setPosition(width(), 116);
    side->getRenderer()->setBackgroundColor("#132c31");
    root->add(side);
    root = side;
    int y = 4, i = selected;
    auto &t = g.tiles[i];
    auto &u = t.unit;
    // Append a button when a callback is supplied, otherwise append a read-only
    // label. Both advance the vertical cursor.
    auto row = [&](string text, Callback f = {}, bool enabled = true) {
        if (f)
            button(text, 5, y, 194, f, enabled);
        else
            label(text, 6, y + 3, 194, 13);
        y += f ? 30 : 23;
    };
    row("Close", [this] {
        selected = -1;
        action.clear();
    });
    row("Hex " + to_string(i + 1) + "   " + (t.land ? "Land " + features[t.feature] : "Sea"));
    if (t.owner >= 0)
        row(g.players[t.owner].name);
    if (t.capital && t.owner >= 0)
        row(g.players[t.owner].city);
    else if (!t.former.empty())
        row(t.former);
    if (u.owner >= 0)
        row(unit ? "View province" : "View unit", [this] {
            unit = !unit;
            action.clear();
        });
    if (unit && u.owner >= 0) {
        row(u.name.empty() ? kinds[u.kind] : u.name);
        row(g.players[u.owner].name);
        row("Health " + to_string(u.hp) + "   Attack " + to_string(u.attack));
        row("Defence " + to_string(u.defence) + "   XP " + to_string(u.xp));
        row(vector<string>{"Isolated", "Adjacent supply", "Friendly supply",
                           "Capital supply"}[g.supply(i)]);
        if (!g.human() || u.owner != g.seat)
            return;
        bool active = u.ready(g.round);
        row("Move", [this] { action = "Move"; }, active && !g.targets(i, false).empty());
        row("Attack", [this] { action = "Attack"; }, active && !g.targets(i, true).empty());
        if (t.land)
            row("Conquer", [this, i] { g.claim(i); }, active && t.owner != g.seat);
        if (u.kind == 3)
            row("Land infantry", [this] { action = "Land"; }, active);
        for (int r : {1, 2, 3}) {
            if (r == 3 && !t.land)
                continue;
            auto s = specs[u.kind];
            bool ok = r == 3 ? u.defence < s.defence
                             : g.supply(i) && (r == 1 ? u.hp < s.hp : u.attack < s.attack);
            row(
                vector<string>{"", "Repair", "Resupply", "Entrench"}[r],
                [this, i, r] {
                    g.recover(i, r);
                    action.clear();
                },
                active && ok);
        }
        if (u.order && u.order <= 4)
            row("Cancel " + orders[u.order], [&u] { u.order = 0; });
        row(
            "Rename",
            [this, &u] {
                ask(
                    "Unit name",
                    [this, &u] {
                        require(!input.empty());
                        u.name = input;
                        u.renamed = true;
                    },
                    true, u.name);
            },
            !u.renamed);
        row("Delete unit", [this, i] {
            ask("Delete this unit?", [this, i] {
                g.remove(i);
                unit = false;
                action.clear();
            });
        });
        return;
    }
    if (!t.land)
        return;
    bool own = g.human() && t.owner == g.seat;
    if (own && t.capital)
        row("Rename city", [this] {
            ask(
                "City name",
                [this] {
                    require(!input.empty());
                    g.players[g.seat].city = input;
                },
                true, g.players[g.seat].city);
        });
    bool any = false;
    for (int r : {1, 2, 0, 3}) {
        string text = resources[r] + "   " + to_string(t.stock[r]);
        if (!own) {
            row(text);
            continue;
        }
        bool ok = g.improvement(i, r) > 0;
        any |= ok;
        row(text + "  +", [this, i, r] { g.improve(i, r); }, ok);
    }
    if (!own)
        return;
    row(
        "Increase all",
        [this, i] {
            for (int r : {1, 2, 0, 3})
                g.improve(i, r);
        },
        any);
    int slots = g.freeSlots(g.seat);
    row("Upgrades " + to_string(g.budget(g.seat)) + "  Free slots " + to_string(slots));
    combo(kinds, kind, 5, y, 194, true);
    y += 31;
    row(
        "Produce   " + to_string(specs[kind].men) + " / " + to_string(specs[kind].factories),
        [this, i] {
            status = g.produce(i, kind) ? "Production queued" : "Check resources and coast";
        },
        slots > 0);
    for (int k = 0; k < 5; k++) {
        int pending = count(t.pending.begin(), t.pending.end(), k),
            ready = count(t.ready.begin(), t.ready.end(), k);
        if (pending)
            row("Queued " + kinds[k] + " × " + to_string(pending));
        if (ready)
            row("Deploy " + kinds[k] + " × " + to_string(ready), [this, k] {
                deployKind = k;
                action = "Deploy";
            });
    }
}
void App::select(int i, bool marker) {
    dirty = true;
    status.clear();
    if (action == "Attack" && has(g.targets(selected, true), i)) {
        // Remember the attacking tile until the player accepts the combat preview.
        int from = selected;
        auto b = g.preview(from, i);
        action.clear();
        ask("Attack hex " + to_string(i + 1) + "?   " + to_string(int(100 * b.chance)) +
                "% chance of victory",
            [this, from, i] {
                if (g.attack(from, i) && !g.history.empty())
                    status = g.history.back().detail;
            });
        return;
    }
    if (action == "Deploy")
        marker = g.deploy(selected, i, deployKind);
    if (action == "Move" || (action == "Land" && g.tiles[i].land))
        marker = g.move(selected, i);
    action.clear();
    selected = i;
    unit = marker && g.tiles[i].unit.owner >= 0;
}
void App::stats() {
    button("History", w - 284, 16, 126, [this] {
        frame = int(timeline.size()) - 1;
        show(Page::History);
    });
    button("Back", w - 148, 16, 130, [this] { show(Page::Match); });
    label("Round " + to_string(g.round) + "   ·   Statistics", 20, 16, w - 190, 19);
    int y = 65;
    for (int i = 0; i < int(g.players.size()); i++) {
        auto &p = g.players[i];
        label(p.name, 20, y, 175);
        label("Land " + to_string(g.land(i)) + "    Units " + to_string(g.count(i)) + "    Built " +
                  to_string(p.built) + "    Kills " + to_string(p.kills) + "    Lost " +
                  to_string(p.lost),
              198, y, w - 210, 13);
        y += 29;
    }
    label("Recent events", 20, y + 10, 220, 17);
    y += 44;
    for (auto it = g.history.rbegin(); it != g.history.rend() && y < h - 30; ++it, y += 23)
        label(to_string(it->round) + "    " + it->detail, 20, y, w - 40, 13);
}
} // namespace hexgame
