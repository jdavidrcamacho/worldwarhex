// Session snapshots, territory replay and per-player statistics charts.

#include "app.hpp"
namespace hexgame {
using namespace std;
void App::record() {
    Snapshot frame{g.round, {}, vector<array<int, 9>>(g.players.size())};
    frame.owner.reserve(g.tiles.size());
    for (auto &t : g.tiles) {
        frame.owner.push_back(t.owner);
        if (t.owner >= 0) {
            auto &m = frame.metrics[t.owner];
            m[0]++;
            for (int k = 0; k < 4; k++)
                m[5 + k] += t.stock[k];
            // Subtract current reservations so the chart agrees with the match
            // toolbar.
            for (int kind : t.pending) {
                m[5] -= specs[kind].men;
                m[8] -= specs[kind].factories;
            }
            m[8] -= 15 * t.legacy;
        }
        if (t.unit.owner >= 0) {
            auto &m = frame.metrics[t.unit.owner];
            m[1]++;
            m[2] += t.unit.hp;
        }
    }
    for (size_t i = 0; i < g.players.size(); i++) {
        frame.metrics[i][3] = g.players[i].built;
        frame.metrics[i][4] = g.players[i].lost;
    }
    timeline.push_back(std::move(frame));
}
void App::history() {
    auto &snap = timeline.at(frame);
    button("Back", w - 142, 12, 126, [this] { show(Page::Stats); });
    combo({"Territory", "Provinces", "Units", "Health", "Built", "Lost", "Manpower", "Food",
           "Energy", "Factories"},
          metricIndex, 12, 12, 154, true);
    label("Round " + to_string(snap.round), 224, 16, 112);
    button("<", 174, 12, 40, [this] { --frame; }, frame > 0);
    button(">", 336, 12, 40, [this] { ++frame; }, frame + 1 < int(timeline.size()));
    for (int i = 0; i < int(g.players.size()); ++i) {
        auto value = snap.metrics[i][max(0, metricIndex - 1)];
        label(to_string(value) + "   " + g.players[i].name, 22 + (i % 3) * (w / 3),
              52 + (i / 3) * 25, w / 3 - 28, 13);
    }
}
void App::plot() {
    for (int i = 0; i < int(g.players.size()); ++i) {
        sf::RectangleShape dot({10, 10});
        dot.setPosition({float(8 + (i % 3) * (w / 3)), float(56 + (i / 3) * 25)});
        dot.setFillColor(color(i));
        window.draw(dot);
    }
    if (!metricIndex) {
        drawMap();
        return;
    }
    // Scale over the entire session so stepping back through snapshots leaves the
    // axes fixed.
    int top = 1;
    for (auto &snap : timeline)
        for (auto &m : snap.metrics)
            top = max(top, m[metricIndex - 1]);
    for (int i = 0; i < int(g.players.size()); ++i) {
        sf::VertexArray line(sf::PrimitiveType::LineStrip);
        for (int j = 0; j <= frame; j++) {
            sf::Vector2f pos(22.f + (w - 44.f) * j / max(1, int(timeline.size()) - 1),
                             h - 36.f -
                                 (h - 160.f) * timeline[j].metrics[i][metricIndex - 1] / top);
            line.append({pos, color(i)});
            if (j == frame) {
                sf::CircleShape dot(4);
                dot.setPosition(pos - sf::Vector2f(4, 4));
                dot.setFillColor(color(i));
                window.draw(dot);
            }
        }
        window.draw(line);
    }
}
} // namespace hexgame
