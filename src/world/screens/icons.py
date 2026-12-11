"""Small original pixel icons rendered as transparent Tk images."""

import tkinter as tk

_GLYPHS = {
    "manpower": (
        "#5166a7",
        (
            "..####..",
            "..####..",
            "...##...",
            "..####..",
            ".######.",
            ".######.",
            ".##..##.",
            "........",
        ),
    ),
    "food": (
        "#4e793e",
        (
            ".....##.",
            "...####.",
            "..###...",
            ".####...",
            ".###.#..",
            ".##.#...",
            "..##....",
            ".#......",
        ),
    ),
    "energy": (
        "#a96813",
        (
            "....##..",
            "...##...",
            "..##....",
            ".######.",
            "...###..",
            "...##...",
            "..##....",
            "..#.....",
        ),
    ),
    "factories": (
        "#7c586d",
        (
            ".##.....",
            ".##.....",
            ".##..#..",
            ".##.##..",
            ".######.",
            ".#.#.#..",
            ".######.",
            "........",
        ),
    ),
    "division": (
        "#577143",
        (
            "..####..",
            ".######.",
            "...##...",
            "..####..",
            ".#.##.#.",
            "...##...",
            "..#..#..",
            "..#..#..",
        ),
    ),
    "fleet": (
        "#286e83",
        (
            "...#....",
            "...##...",
            "...###..",
            "...####.",
            "...#....",
            "########",
            ".######.",
            "..####..",
        ),
    ),
}


def make_icon(parent: tk.Misc, name: str) -> tk.PhotoImage:
    """Render a 16-pixel icon with transparent space around its silhouette."""
    color, rows = _GLYPHS[name]
    icon = tk.PhotoImage(master=parent, width=16, height=16)
    for y, row in enumerate(rows):
        for x, pixel in enumerate(row):
            if pixel == "#":
                icon.put(color, to=(2 * x, 2 * y, 2 * x + 2, 2 * y + 2))
    return icon
