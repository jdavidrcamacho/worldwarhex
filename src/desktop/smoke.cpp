// Display-dependent regression checks for controls, rendering and checkpoints.

#include "app.hpp"
namespace hexgame {
void App::smoke() {
    // Render before reading the framebuffer so the PNG includes pending UI changes.
    auto capture = [&](string name) {
        render();
        sf::Texture tex(window.getSize());
        tex.update(window);
        require(tex.copyToImage().saveToFile(name + ".png"));
    };
    // Send a complete left click to the GUI and forward unhandled presses to the
    // map.
    auto click = [&](sf::Vector2i pos) {
        sf::Event press = sf::Event::MouseButtonPressed{sf::Mouse::Button::Left, pos};
        if (!gui.handleEvent(press))
            mouse(press);
        gui.handleEvent(sf::Event::MouseButtonReleased{sf::Mouse::Button::Left, pos});
        render();
    };
    capture("home");
    window.setSize({630, 540});
    resize({630, 540});
    n = 6;
    seed = "42";
    show(Page::Setup);
    capture("setup");
    click({388, 480});
    require(page == Page::Preview, "Preview button");
    capture("preview");
    click({545, 49});
    require(page == Page::Match, "Start button");
    int i = g.players[g.seat].start;
    select(i, false);
    zoom = 4;
    pan = sf::Vector2f(width() / 2.f, h / 2.f + 30) - point(g.tiles[i]);
    capture("province");
    click({500, 382});
    require(g.budget(g.seat) == 6, "Increase all");
    require(g.produce(i, 0));
    int round = g.round;
    click({550, 16});
    require(advance && !nextButton->isEnabled(), "Next round starts cooldown");
    advance = false;
    next();
    dirty = true;
    click({550, 16});
    requestAdvance();
    require(!advance && g.round == round + 1, "Ignore repeat turn requests");
    capture("cooldown");
    sf::sleep(sf::seconds(1));
    render();
    require(nextButton->isEnabled(), "Next round re-enabled");
    require(Game::load("saves/autosaves/match-42.autosave.json").round == g.round);
    show(Page::Stats);
    capture("stats");
    show(Page::History);
    frame = 1;
    capture("history");
    metricIndex = 2;
    capture("plot");
    show(Page::Match);
    capture("match");
    // Exercise both regions of an occupied tile using the same click path as the desktop.
    auto &tank = g.tiles[i].unit;
    tank.owner = g.seat;
    tank.kind = 2;
    tank.hp = 120;
    tank.attack = 100;
    select(i, false);
    zoom = 8;
    pan = {};
    pan = sf::Vector2f(width() / 2.f, h / 2.f + 30) - point(g.tiles[i]);
    render();
    click(sf::Vector2i(point(g.tiles[i])));
    require(unit && selected == i, "Marker selection");
    capture("tank");
    click(sf::Vector2i(point(g.tiles[i]) + sf::Vector2f(.75f * radius(), 0)));
    require(!unit && selected == i, "Province selection");
    for (layer = 0; layer < 8; layer++) {
        dirty = true;
        render();
    }
    layer = 0;
    dirty = true;
    render();
    click({159, 65});
    require(tank.order == 3, "Entrench all");
    g.remove(i);
    // Sample the middle dash on the top edge of a contested province.
    {
        auto saved = g;
        auto originalPan = pan;
        int j = g.tiles[i].near.front();
        auto &tile = g.tiles[j];
        tile = {};
        tile.land = true;
        tile.x = saved.tiles[j].x;
        tile.y = saved.tiles[j].y;
        tile.near = saved.tiles[j].near;
        tile.owner = (g.seat + 1) % g.players.size();
        tile.unit.owner = g.seat;
        tile.unit.hp = 100;
        select(j, true);
        pan += sf::Vector2f(width() / 2.f, h / 2.f + 30) - point(tile);
        // Force a map redraw and read the expected dash pixel in texture
        // coordinates.
        auto sample = [&] {
            dirty = true;
            render();
            auto pixel = point(tile) - sf::Vector2f(0, 116 + .727f * radius());
            return board.getTexture().copyToImage().getPixel(sf::Vector2u(pixel));
        };
        auto before = sample();
        require(g.claim(j) && sample() == color(g.seat), "Pending conquest colour");
        capture("conquest");
        tile.unit.order = 0;
        require(sample() == before, "Cancelled conquest clears marker");
        require(g.claim(j), "Reissue conquest");
        g.resolve();
        require(tile.owner == tile.unit.owner && sample() != color(tile.owner),
                "Resolved conquest clears marker");
        g = std::move(saved);
        pan = originalPan;
        select(i, false);
    }
    for (auto &tile : g.tiles)
        if (tile.land && tile.owner < 0 && g.land(g.seat) < Game::maxUnits)
            tile.owner = g.seat;
    g.tiles[i].ready.insert(g.tiles[i].ready.end(), g.freeSlots(g.seat), 0);
    require(g.count(g.seat) == 50, "Full unit roster");
    dirty = true;
    capture("unit-limit");
    click({468, 502});
    require(modal, "Save dialog");
    capture("save");
}
} // namespace hexgame
