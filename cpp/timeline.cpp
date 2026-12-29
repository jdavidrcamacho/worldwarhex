#include "ui.hpp"
namespace hexgame {
using namespace std;
void App::record() {
    Snapshot frame{game.round, {}, vector<array<int, 9>>(game.players.size())};
    frame.owner.reserve(game.tiles.size());
    for (auto &t : game.tiles) {
        frame.owner.push_back(t.owner);
        if (t.owner >= 0) {
            auto &m = frame.metrics[t.owner];
            m[0]++;
            for (int k = 0; k < 4; k++)
                m[5 + k] += t.stock[k];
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
    for (size_t i = 0; i < game.players.size(); i++) {
        frame.metrics[i][3] = game.players[i].built;
        frame.metrics[i][4] = game.players[i].lost;
    }
    timeline.push_back(std::move(frame));
}
void App::replay(int frame) {
    int metric = stoi(call({".stats.metric", "current"}));
    auto &snap = timeline.at(frame);
    string c = ".stats.map";
    call({c, "delete", "all"});
    call({".stats.round", "configure", "-label", "Round " + to_string(snap.round)});
    if (metric == 10) {
        double r = min(550. / (1.5 * game.cols + .5), 245. / (sqrt(3.) * (game.rows + .5)));
        double x = 280 - r * .75 * (game.cols - 1), y = 127 - r * sqrt(3.) * (game.rows - .5) / 2;
        for (size_t i = 0; i < game.tiles.size(); i++) {
            auto &t = game.tiles[i];
            int p = snap.owner[i];
            vector<string> args = {c, "create", "polygon"};
            for (int k = 0; k < 6; k++) {
                double a = k * acos(-1.) / 3;
                args.push_back(to_string(x + r * (t.x + cos(a))));
                args.push_back(to_string(y + r * (t.y + sin(a))));
            }
            args.insert(args.end(), {"-fill",
                                     p >= 0   ? game.players[p].color
                                     : t.land ? "#c8bf90"
                                              : "#397e91",
                                     "-outline", ""});
            call(args);
        }
        return;
    }
    bool compare = metric == 9;
    int low = compare ? 3 : metric, high = compare ? 4 : metric;
    int peak = 1;
    for (auto &f : timeline)
        for (auto &m : f.metrics)
            for (int k = low; k <= high; k++)
                peak = max(peak, m.at(k));
    call({c, "create", "text", "12", "12", "-anchor", "w", "-text",
          to_string(peak) + (compare ? "   Built (solid)   Lost (dashed)" : ""), "-fill", "white"});
    for (int k = low; k <= high; k++)
        for (size_t p = 0; p < game.players.size(); p++) {
            string color = game.players[p].color;
            vector<string> line = {c, "create", "line"};
            for (size_t j = 0; j < timeline.size(); j++) {
                line.push_back(to_string(20 + 520. * j / max(size_t(1), timeline.size() - 1)));
                line.push_back(to_string(222 - 192. * timeline[j].metrics[p][k] / peak));
            }
            if (timeline.size() > 1) {
                line.insert(line.end(), {"-fill", color, "-width", "2", "-dash",
                                         k == high && compare ? "5 3" : ""});
                call(line);
            }
            if (k == low)
                call({c, "create", "text", to_string(47 + 91 * p), "240", "-text",
                      "P" + to_string(p + 1) + " " + to_string(snap.metrics[p][k]) +
                          (compare ? " / " + to_string(snap.metrics[p][4]) : ""),
                      "-fill", color});
        }
}
} // namespace hexgame
