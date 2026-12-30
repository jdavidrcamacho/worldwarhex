// Map rendering and hit testing for live games, previews and territory history.

#include "app.hpp"
namespace hexgame {
using namespace std;
using sf::Color;
using sf::Vector2f;
Color App::color(int p) const {
    static const unsigned palette[] = {0x0072b2ff, 0xe69f00ff, 0x009e73ff,
                                       0xcc79a7ff, 0x56b4e9ff, 0xd55e00ff};
    return Color(accessible ? palette[p]
                            : (stoul(g.players[p].color.substr(1), nullptr, 16) << 8) | 255);
}
// Returns the smallest flat-topped hex radius containing offset d. Comparing this
// with the drawn radius excludes the corners of the bounding box.
static float metric(Vector2f d) {
    return max(abs(d.y) / .8660254f, abs(d.x) + abs(d.y) * .57735027f);
}
// Draws an inset dashed boundary in the colour of the pending claimant.
static void drawClaim(sf::RenderTarget &target, Vector2f center, float radius, Color claimant) {
    // Keep the dashes inside the selection outline and outside the unit counter.
    int pieces = radius < 20 ? 1 : 3;
    float step = .84f * radius / pieces;
    sf::RectangleShape dash({step * .7f, radius * .10f});
    dash.setOrigin(dash.getSize() / 2.f);
    dash.setFillColor(claimant);
    for (int side = 0; side < 6; ++side) {
        auto angle = sf::degrees(60.f * side);
        dash.setRotation(angle);
        for (int j = 0; j < pieces; ++j) {
            Vector2f offset((j - (pieces - 1) / 2.f) * step, -.727f * radius);
            dash.setPosition(center + offset.rotatedBy(angle));
            target.draw(dash);
        }
    }
}
void App::mouse(const sf::Event &e) {
    if (auto m = e.getIf<sf::Event::MouseMoved>(); m && drag) {
        Vector2f pos(m->position);
        pan += pos - last;
        last = pos;
        redraw = true;
    }
    if (e.is<sf::Event::MouseButtonReleased>())
        drag = false;
    // Exclude the toolbar, sidebar and footer from map gestures.
    auto inside = [&](sf::Vector2i p) {
        return p.x >= 0 && p.x < width() && p.y >= 116 && p.y < h - 56;
    };
    if (auto s = e.getIf<sf::Event::MouseWheelScrolled>(); s && inside(s->position)) {
        Vector2f anchor = Vector2f(s->position) - Vector2f(width() / 2.f, h / 2.f + 30);
        float old = zoom;
        zoom = clamp(zoom * pow(1.2f, s->delta), 1.f, 18.f);
        pan = anchor + (pan - anchor) * (zoom / old);
        redraw = true;
    }
    auto m = e.getIf<sf::Event::MouseButtonPressed>();
    if (!m || !inside(m->position))
        return;
    Vector2f pos(m->position);
    if (m->button == sf::Mouse::Button::Right) {
        drag = true;
        last = pos;
        return;
    }
    if (m->button != sf::Mouse::Button::Left)
        return;
    if (mini && pos.x < 174 && pos.y > h - 168) {
        pan = radius() * Vector2f((.5f - (pos.x - 6) / 164) * 1.5f * g.cols,
                                  (.5f - (pos.y - h + 164) / 104) * 1.73205f * g.rows);
        redraw = true;
        return;
    }
    for (int i = 0; i < int(g.tiles.size()); i++) {
        auto d = pos - point(g.tiles[i]);
        if (metric(d) > radius())
            continue;
        select(i, layer != 2 && max(abs(d.x), abs(d.y)) <= .51f * radius());
        break;
    }
}
void App::drawMap() {
    if (redraw) {
        sf::Vector2u dims(width(), h - 172);
        if (board.getSize() != dims)
            require(board.resize(dims), "Map texture allocation failed");
        board.setView(sf::View(sf::FloatRect({0, 116}, Vector2f(dims))));
        board.clear({15, 37, 43});
        float r = radius();
        // Centre UTF-8 map labels by visible glyph bounds, including the font
        // bearing.
        auto text = [&](string s, Vector2f pos, float height, Color c) {
            sf::Text l(font, sf::String::fromUtf8(s.begin(), s.end()), max(7, int(height)));
            auto b = l.getLocalBounds();
            l.setOrigin(b.position + b.size / 2.f);
            l.setPosition(pos);
            l.setFillColor(c);
            board.draw(l);
        };
        // Draw a solid rectangle from its upper-left corner in map pixel
        // coordinates.
        auto rect = [&](Vector2f pos, float a, float b, Color c) {
            sf::RectangleShape box({a, b});
            box.setPosition(pos);
            box.setFillColor(c);
            board.draw(box);
        };
        bool replay = page == Page::History;
        set<int> danger;
        if (layer == 7 && !replay)
            for (int i = 0; i < int(g.tiles.size()); i++)
                if (g.tiles[i].unit.owner >= 0 && g.tiles[i].unit.owner != g.seat)
                    for (int j : g.targets(i, true))
                        danger.insert(j);
        vector<int> targets;
        if (!action.empty() && selected >= 0) {
            if (action == "Deploy") {
                for (int j : g.tiles[selected].near)
                    if (g.tiles[j].land == (deployKind < 3) && g.tiles[j].unit.owner < 0)
                        targets.push_back(j);
            } else
                targets = g.targets(selected, action == "Attack");
        }
        sf::CircleShape hex(r, 6);
        hex.setOrigin({r, r});
        hex.setRotation(sf::degrees(30));
        // Keep the visible tile indices for a second pass so neighbouring hex fills
        // cannot cover labels or counters.
        vector<int> visible;
        for (int i = 0; i < int(g.tiles.size()); i++) {
            auto &t = g.tiles[i];
            auto pos = point(t);
            if (pos.x < -r || pos.x > width() + r || pos.y < 116 - r || pos.y > h - 56 + r)
                continue;
            visible.push_back(i);
            bool coast = any_of(t.near.begin(), t.near.end(),
                                [&](int j) { return g.tiles[j].land != t.land; });
            Color fill = t.land  ? Color(204, 193, 145)
                         : coast ? Color(81, 155, 154)
                                 : Color(57, 126, 145);
            if (replay) {
                int p = timeline.at(frame).owner[i];
                if (p >= 0)
                    fill = color(p);
            } else {
                if (t.owner >= 0 && layer != 2) {
                    auto c = color(t.owner);
                    // Blend each channel using the territory tint percentage.
                    auto mix = [&](int a, int b) { return (a * (100 - tint) + b * tint) / 100; };
                    fill = layer == 1 ? c
                                      : Color(mix(fill.r, c.r), mix(fill.g, c.g), mix(fill.b, c.b));
                }
                if (layer == 3) {
                    if (t.owner == g.seat)
                        fill = t.capital ? Color(101, 172, 201) : Color(119, 185, 147);
                    else if (any_of(t.near.begin(), t.near.end(),
                                    [&](int j) { return g.tiles[j].owner == g.seat; }))
                        fill = Color(223, 182, 96);
                }
                if (layer == 4 && t.land)
                    fill = Color(75, min(240, 75 + t.stock[1] / 25), 121);
                if (layer == 5 && t.unit.owner >= 0)
                    fill = color(t.unit.owner);
                if (layer == 6 && t.owner >= 0) {
                    if (coast)
                        fill = Color(118, 175, 198);
                    if (t.stock[3] > 10)
                        fill = Color(190, 118, 85);
                }
                if (danger.contains(i))
                    fill = Color(223, 118, 97);
            }
            bool mark =
                !replay && (i == selected || (has(targets, i) && (action != "Land" || t.land)));
            hex.setPosition(pos);
            hex.setFillColor(fill);
            hex.setOutlineColor(mark ? Color(255, 230, 92) : Color(0, 0, 0, 38));
            hex.setOutlineThickness(mark ? -min(r * .18f, 4.f) : grid ? -.65f : 0.f);
            board.draw(hex);
            if (!replay && layer != 2 && t.unit.order == 4) {
                auto claimant = color(t.unit.owner);
                auto overlay = hex;
                overlay.setOutlineThickness(0);
                overlay.setScale({.9f, .9f});
                overlay.setFillColor({claimant.r, claimant.g, claimant.b, 85});
                board.draw(overlay);
                drawClaim(board, pos, r, claimant);
            }
        }
        if (!replay)
            for (int i : visible) {
                auto &t = g.tiles[i];
                auto &u = t.unit;
                auto pos = point(t);
                if (t.capital && t.owner >= 0) {
                    sf::CircleShape city(.55f * r, 4);
                    city.setOrigin({.55f * r, .55f * r});
                    city.setPosition(pos);
                    city.setFillColor(color(t.owner));
                    board.draw(city);
                    if (labels && r >= 15)
                        text(g.players[t.owner].city, pos - Vector2f(0, .72f * r),
                             min(14.f, r * .33f), Color::Black);
                } else if (t.feature && r >= 11 && (u.owner < 0 || layer == 2)) {
                    static const string icons[] = {"", "∩", "♠", "▲", "≈"};
                    static const Color ink[] = {
                        {}, {121, 69, 32}, {18, 86, 59}, {78, 62, 55}, {19, 102, 155}};
                    text(icons[t.feature], pos, r * .76f, ink[t.feature]);
                }
                if (u.owner < 0 || layer == 2)
                    continue;
                float d = .51f * r;
                auto corner = pos - Vector2f(d, d);
                rect(corner, 2 * d, 2 * d, Color::Black);
                rect(corner + Vector2f(1, 1), 2 * d - 2, 2 * d - 2, color(u.owner));
                Color ink = (u.order || u.moved == g.round || u.deployed == g.round) ? Color::Black
                                                                                     : Color::White;
                if (u.kind == 2) {
                    sf::CircleShape oval(.35f * r);
                    oval.setOrigin({.35f * r, .35f * r});
                    oval.setPosition(pos);
                    oval.setScale({1, .58f});
                    oval.setFillColor(Color::Transparent);
                    oval.setOutlineThickness(-max(1.f, .09f * r));
                    oval.setOutlineColor(ink);
                    board.draw(oval);
                } else if (r >= 8)
                    text(specs[u.kind].symbol, pos, r * (u.kind == 4 ? .49f : .79f), ink);
                if (bars && r >= 10) {
                    rect(corner, 2 * d * u.hp / specs[u.kind].hp, 2, {111, 255, 162});
                    rect(corner + Vector2f(0, 2 * d - 2), 2 * d * u.defence / specs[u.kind].defence,
                         2, {255, 220, 125});
                }
                if (labels && r > 22 && !u.name.empty())
                    text(u.name, pos - Vector2f(0, .66f * r), 12, Color::Black);
            }
        if (mini && !replay) {
            rect({2, float(h - 168)}, 172, 112, {12, 32, 36});
            for (auto &t : g.tiles)
                rect({6 + 164 * float(t.x) / (1.5f * g.cols),
                      h - 164 + 104 * float(t.y) / (1.73205f * g.rows)},
                     164.f / g.cols + 1, 104.f / g.rows + 1,
                     t.owner >= 0 ? color(t.owner)
                     : t.land     ? Color(204, 193, 145)
                                  : Color(75, 151, 154));
        }
        board.display();
        redraw = false;
    }
    sf::Sprite sprite(board.getTexture());
    sprite.setPosition({0, 116});
    window.draw(sprite);
}
} // namespace hexgame
