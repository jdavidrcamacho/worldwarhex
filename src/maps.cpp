// Seeded skirmish terrain, hex adjacency and starting province placement.

#include "game.hpp"
#include <numeric>
namespace hexgame {
using namespace std;
// Store columns contiguously. Odd columns sit half a row lower, which changes the
// diagonal neighbours at each column boundary.
void Game::grid(int size) {
    auto [w, h] = sizes.at(size);
    cols = w;
    rows = h;
    tiles.assign(w * h, {});
    for (int x = 0; x < w; x++)
        for (int y = 0; y < h; y++) {
            int i = x * h + y;
            auto &t = tiles[i];
            t.x = 1.5 * x;
            t.y = sqrt(3.) * (y + .5 * (x % 2));
            for (int a = max(0, x - 1); a <= min(w - 1, x + 1); a++)
                for (int b = max(0, y - 1); b <= min(h - 1, y + 1); b++) {
                    if (a == x ? b != y : b == y || b == y + 2 * (x % 2) - 1)
                        t.near.push_back(a * h + b);
                }
        }
}
void Game::generate(int type, int size, unsigned long long seed, int landPercent) {
    require(players.size() >= 2 && players.size() <= 6 && landPercent >= 5 && landPercent <= 100);
    rng.seed(seed);
    grid(size);
    int w = cols, h = rows, n = w * h;
    auto name = maps.at(type);
    const double tau = 2 * acos(-1.);
    double a = random() * tau, b = random() * tau;
    int crossing = dice(2 * h / 5, 3 * h / 5), split = std::round((.34 + .08 * random()) * w);
    bool mirror = dice(0, 1);
    vector<int> north(w), south(w);
    for (int x = 0; x < w; x++) {
        north[x] = dice(1, h / 7);
        south[x] = dice(1, h / 7);
    }
    int gap = max(4, w / 10);
    for (int x = 3, k = 0; x < w - gap / 2 - 1; x += gap, k++) {
        auto &shore = k % 2 ? south : north;
        int c = x + dice(0, 1), depth = dice(h / 2, 2 * h / 3), width = dice(1, gap / 2);
        for (int j = 0; j < width; j++)
            shore[c + j] = depth - j * depth / (2 * width);
    }
    for (int x = 0; x < w; x++) {
        int top = dice(1, max(2, h / 8)), bottom = h - dice(1, max(2, h / 8));
        double width =
            min({1., abs(x - w / 2) / (.21 * w), x / (.12 * w), (w - 1 - x) / (.12 * w)});
        int low = crossing - std::round(width * (crossing - 1) * (.8 + .2 * random()));
        int high = crossing + std::round(width * (h - 2 - crossing) * (.8 + .2 * random()));
        for (int y = 0; y < h; y++) {
            bool interior = x && y && x < w - 1 && y < h - 1;
            double u = 2. * x / (w - 1) - 1, v = 2 * (y + .5 * (x % 2)) / (h - .5) - 1,
                   angle = atan2(v, u), r = hypot(u, v);
            double shore = 1 + .12 * sin(3 * angle + a) + .06 * sin(7 * angle + b);
            bool &land = tiles[x * h + y].land;
            if (name == "Land" || name == "Lakes")
                land = true;
            else if (name == "Random")
                land = dice(0, 1);
            else if (name == "Bottleneck")
                land = interior && y >= low && y <= high;
            else if (name == "Fjords")
                land = interior && y >= north[x] && y < h - south[x];
            else if (name == "Four continents")
                land =
                    interior && abs(x - (w - 1) * .5) > 1.5 && abs(y - (h - 1) * .5) > 1 + random();
            else if (name == "Three continents") {
                int col = mirror ? w - 1 - x : x;
                land = interior && abs(col - split) > max(1, w / 30) && y >= top && y < bottom &&
                       (col < split ||
                        abs(y - h * (.5 + .08 * sin(tau * col / w + b))) > max(1, h / 20));
            } else if (name == "Two continents")
                land = interior && abs(u - .08 * sin(4 * v + a)) > .13 + .09 * random() &&
                       abs(v) < .95 - .12 * random() - .1 * pow(u, 4);
            else if (name == "Ring")
                land = interior && r >= .48 + .06 * sin(4 * angle + a) &&
                       r <= .91 + .05 * sin(7 * angle + b);
            else if (name == "Pangaea")
                land = interior && hypot(u / .86, v / .82) <= shore;
            else if (name == "Inland sea")
                land = !interior || hypot(u / .68, v / .64) > shore;
            else if (name == "Mediterranean")
                land = x < 2 || x >= w - 2 ||
                       abs(y - h / 2) > (x == w / 3 || x == 2 * w / 3 ? 1 : dice(h / 5, h / 3));
        }
    }
    if (name == "Lakes" || name == "Archipelago") {
        bool islands = name == "Archipelago";
        int nx = islands ? 4 : max(3, w / 10), ny = islands ? 3 : max(2, h / 9);
        for (int i = 0; i < nx; i++)
            for (int j = 0; j < ny; j++) {
                int l = i * w / nx, t = j * h / ny, c = (i + 1) * w / nx - l,
                    d = (j + 1) * h / ny - t;
                double cx = l + c * (.32 + .36 * random()), cy = t + d * (.32 + .36 * random()),
                       rx = c * (.18 + .2 * random()), ry = d * (.18 + .2 * random());
                for (int x = l + 1; x < l + c - 1; x++)
                    for (int y = t + 1; y < t + d - 1; y++)
                        if (hypot((x - cx) / rx, (y - cy) / ry) <= 1)
                            tiles[x * h + y].land = islands;
            }
    }
    vector<int> ids(n);
    iota(ids.begin(), ids.end(), 0);
    shuffle(ids.begin(), ids.end(), rng);
    // Combine coarse and fine elevation fields, then take the highest half to keep
    // the land fraction stable across seeds.
    if (name == "Asymmetrical") {
        vector<double> height(n);
        for (int scale : {12, 6, 3, 1}) {
            vector<double> noise((w / scale + 2) * (h / scale + 2));
            for (auto &f : noise)
                f = random();
            for (int i : ids) {
                int x = i / h, y = i % h, stride = h / scale + 2,
                    k = x / scale * stride + y / scale;
                double dx = double(x % scale) / scale, dy = double(y % scale) / scale;
                height[i] +=
                    sqrt(scale) * ((noise[k] * (1 - dx) + noise[k + stride] * dx) * (1 - dy) +
                                   (noise[k + 1] * (1 - dx) + noise[k + stride + 1] * dx) * dy);
            }
        }
        sort(ids.begin(), ids.end(), [&](int i, int j) { return height[i] > height[j]; });
        for (int i = 0; i < n / 2; i++)
            tiles[ids[i]].land = true;
    }
    vector<int> starts;
    // Reserve a small patch around each capital before distributing the rest of the
    // requested land budget.
    if (name == "Custom") {
        int remaining = std::round(n * landPercent / 100.);
        for (size_t k = 0; k < players.size(); k++) {
            double angle = tau * k / players.size();
            int i = std::round((w - 1) * (.5 + .32 * cos(angle))) * h +
                    std::round((h - 1) * (.5 + .32 * sin(angle)));
            starts.push_back(i);
            for (int j = i - 1; j <= i + 1; j++) {
                tiles[j].land = true;
                remaining--;
            }
        }
        for (int i : ids)
            if (remaining > 0 && !tiles[i].land) {
                tiles[i].land = true;
                remaining--;
            }
    }
    // Maximize the distance to the closest existing capital. The shuffled tile order
    // breaks ties and selects the first suitable capital.
    while (starts.size() < players.size()) {
        double best = -1;
        int site = -1;
        for (int i : ids) {
            auto &t = tiles[i];
            if (!t.land || has(starts, i) ||
                count_if(t.near.begin(), t.near.end(), [&](int j) { return tiles[j].land; }) < 2)
                continue;
            double score = 1e6;
            for (int j : starts)
                score = min(score, distance(t, tiles[j]));
            if (score > best) {
                site = i;
                best = score;
            }
        }
        require(site >= 0, "No viable capital");
        starts.push_back(site);
    }
    shuffle(starts.begin(), starts.end(), rng);
    vector<string> names = {
#include "cities.inc"
    };
    shuffle(names.begin(), names.end(), rng);
    for (int p = 0; p < int(players.size()); p++) {
        auto &pl = players[p];
        pl.start = starts[p];
        pl.id = "player-" + to_string(p + 1);
        pl.city = names[p];
        auto &t = tiles[pl.start];
        t.owner = p;
        t.original = t.capital = true;
        t.stock = {1000, 1000, 1000, 10};
    }
    for (auto &t : tiles)
        if (t.land && !t.capital) {
            int f = dice(0, 1000), e = dice(0, 1000);
            t.stock = {dice(0, f), f, e, dice(0, e / 100)};
            int z = dice(1, 100);
            t.feature = z <= 65 ? 0 : z <= 72 ? 1 : z <= 86 ? 2 : z <= 93 ? 3 : 4;
        }
    seat = first = dice(0, players.size() - 1);
    if (!human() &&
        any_of(players.begin(), players.end(), [](auto &p) { return p.style == "human"; })) {
        computer({});
        next();
    }
}
} // namespace hexgame
