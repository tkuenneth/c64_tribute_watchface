import io
import os
import subprocess
import sys
import tempfile

ARTWORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ARTWORK)
MASTER = os.path.join("artwork", "app_icon.svg")
STORE_PNG = os.path.join(
    "fastlane", "metadata", "android", "en-US", "images", "icon.png")
FOREGROUND = os.path.join(
    "mobile", "src", "main", "res", "drawable", "ic_launcher_foreground.xml")
MONOCHROME = os.path.join(
    "mobile", "src", "main", "res", "drawable", "ic_launcher_monochrome.xml")
ADAPTIVE = os.path.join(
    "mobile", "src", "main", "res", "mipmap-anydpi-v26", "ic_launcher.xml")
LEGACY = os.path.join(
    "mobile", "src", "main", "res", "mipmap-anydpi", "ic_launcher.xml")

COLOR_NAMES = {"#6C5EB5": "@color/c64_light_blue", "#352879": "@color/c64_blue"}
STORE_PX = 512
STORE_SCREEN_SHARE_OF_THE_ICON = 0.75
LEGACY_INSET = 18
VIEWPORT = 108

C64_LIGHT_BLUE, C64_BLUE = COLOR_NAMES

C64_SCREEN_WITH_TEXT_AND_CURSOR = [
    ("wide light blue border around the screen, fills the whole icon", "background", (0, 0, 108, 108), C64_LIGHT_BLUE),
    ("blue square screen in the centre of the icon", "screen", (34, 34, 40, 40), C64_BLUE),
    ("text on the screen, first character, drawn as a block", "cell1", (39, 44, 8, 8), C64_LIGHT_BLUE),
    ("text on the screen, second character, to its right", "cell2", (50, 44, 8, 8), C64_LIGHT_BLUE),
    ("text on the screen, third character, to its right", "cell3", (61, 44, 8, 8), C64_LIGHT_BLUE),
    ("block cursor at the start of the next line, below the first character", "cursor", (39, 57, 8, 8), C64_LIGHT_BLUE),
]
RECTS = {name: place + (colour,) for _, name, place, colour in C64_SCREEN_WITH_TEXT_AND_CURSOR}
SCREEN_TEXT_AND_CURSOR = [name for name in RECTS if name != "background"]

ADAPTIVE_ICON = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />
</adaptive-icon>
"""


def write_master(root):
    def rect(name, indent):
        return '%s<rect id="%s" x="%d" y="%d" width="%d" height="%d" fill="%s"/>' % ((indent, name) + RECTS[name])

    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % ((VIEWPORT,) * 4),
             rect("background", "  "),
             '  <g id="foreground">']
    lines += [rect(name, "    ") for name in SCREEN_TEXT_AND_CURSOR]
    lines += ["  </g>", "</svg>"]
    write(root, MASTER, "\n".join(lines) + "\n")


def artwork_rects(rects):
    return [rects[name] for name in SCREEN_TEXT_AND_CURSOR]


def number(value):
    return str(int(value)) if value == int(value) else repr(value)


def path_data(x, y, w, h):
    return "M%s,%sh%sv%sh-%sz" % (
        number(x), number(y), number(w), number(h), number(w))


def vector(width_dp, viewport, paths):
    lines = [
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        '    android:width="%ddp"' % width_dp,
        '    android:height="%ddp"' % width_dp,
        '    android:viewportWidth="%s"' % number(viewport),
        '    android:viewportHeight="%s">' % number(viewport),
    ]
    for fill, extra, data in paths:
        lines.append("  <path")
        lines.append('      android:fillColor="%s"' % fill)
        for name, value in extra:
            lines.append('      android:%s="%s"' % (name, value))
        lines.append('      android:pathData="%s" />' % data)
    lines.append("</vector>")
    return "\n".join(lines) + "\n"


def write(root, path, text):
    target = os.path.join(root, path)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    io.open(target, "w", encoding="utf-8", newline="\n").write(text)
    print("wrote %s" % path.replace(os.sep, "/"))


def write_foreground(root, viewport, rects):
    paths = [(COLOR_NAMES[fill], (), path_data(x, y, w, h))
             for x, y, w, h, fill in artwork_rects(rects)]
    write(root, FOREGROUND, vector(int(viewport), viewport, paths))


def write_white_screen_with_text_and_cursor_cut_out(root, viewport, rects):
    data = "".join(path_data(x, y, w, h)
                   for x, y, w, h, _ in artwork_rects(rects))
    write(root, MONOCHROME,
          vector(int(viewport), viewport,
                 [("#FFFFFF", (("fillType", "evenOdd"),), data)]))


def write_legacy(root, viewport, rects):
    inner = viewport - 2 * LEGACY_INSET
    paths = [(COLOR_NAMES[rects["background"][4]], (),
              path_data(LEGACY_INSET, LEGACY_INSET, inner, inner))]
    paths += [(COLOR_NAMES[fill], (), path_data(x, y, w, h))
              for x, y, w, h, fill in artwork_rects(rects)]
    write(root, LEGACY, vector(int(inner), viewport, paths))


def write_store_icon_with_a_larger_screen(root, viewport, rects):
    scale = STORE_PX / viewport
    centre = viewport / 2
    enlargement = viewport * STORE_SCREEN_SHARE_OF_THE_ICON / rects["screen"][2]

    def snap(value):
        return int(round((centre + (value - centre) * enlargement) * scale))

    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
             'viewBox="0 0 %d %d">' % ((STORE_PX,) * 4),
             '<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
             % (STORE_PX, STORE_PX, rects["background"][4])]
    for x, y, w, h, fill in artwork_rects(rects):
        left, top = snap(x), snap(y)
        lines.append('<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>'
                     % (left, top, snap(x + w) - left, snap(y + h) - top, fill))
    lines.append("</svg>")

    target = os.path.join(root, STORE_PNG)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        source, rendered = os.path.join(folder, "icon.svg"), os.path.join(folder, "icon.png")
        io.open(source, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
        subprocess.run(["rsvg-convert", "-o", rendered, source], check=True)
        subprocess.run(["magick", rendered, "-strip", "PNG32:" + target], check=True)
    print("wrote %s" % STORE_PNG.replace(os.sep, "/"))


def main(root):
    write_master(root)
    write(root, ADAPTIVE, ADAPTIVE_ICON)
    write_foreground(root, VIEWPORT, RECTS)
    write_white_screen_with_text_and_cursor_cut_out(root, VIEWPORT, RECTS)
    write_legacy(root, VIEWPORT, RECTS)
    write_store_icon_with_a_larger_screen(root, VIEWPORT, RECTS)


main(sys.argv[1] if len(sys.argv) > 1 else ROOT)
