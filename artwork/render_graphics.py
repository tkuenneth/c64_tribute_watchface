import os
import subprocess
import sys
import tempfile

ARTWORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ARTWORK)
FONTS = os.path.join(ARTWORK, "fonts")
LISTING = os.path.join("fastlane", "metadata", "android", "en-US")
FEATURE_GRAPHIC = os.path.join(LISTING, "images", "featureGraphic.png")
GITHUB_PREVIEW = os.path.join("artwork", "GitHub social media preview.png")

SCENE_WIDTH, SCENE_HEIGHT = 1024, 500
CENTRE_X, CENTRE_Y = SCENE_WIDTH / 2, SCENE_HEIGHT / 2
PLAY_CUTOFF = 0.15
PREVIEW_MARGIN = 0.05

CELL_STEP = 64
CELL_SIZE = 60
CELL_TOP = -6
CELL_ROWS = 8
CELL_COLUMNS = 16
CELL_OPACITIES = (0.03, 0.06, 0.1)

FACE_RADIUS = 312
FACE_BORDER = 20
SHADOW_RADIUS = 316
SHADOW_DROP = 12

LINE_START = 330
NAME_LINES = ((172, 104), (262, 84), (350, 84))
NAME_TOP = 97
NAME_END = 742
SIGNATURE = "tkuenneth.dev"
SIGNATURE_START, SIGNATURE_BASELINE, SIGNATURE_SIZE = 333, 408, 40
CURSOR_LEFT, CURSOR_TOP, CURSOR_SIZE = 592, 374, 44

LIGHT_VIOLET = "#4A1FB8"
DARK_VIOLET = "#290870"
NEAR_BLACK = "#100502"
SCREEN_VIOLET = "#231167"
CELL_LAVENDER = "#A48BE6"
LIGHT_BLUE = "#B19EFF"


def title():
    with open(os.path.join(ROOT, LISTING, "title.txt"), encoding="utf-8") as source:
        return source.read().split()


def text(x, y, size, content, weight):
    return (f'<text x="{x}" y="{y}" font-family="Barlow" font-weight="{weight}" font-size="{size}" '
            f'fill="{LIGHT_BLUE}">{content}</text>')


def rect(x, y, width, height, fill, opacity=1):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}" opacity="{opacity}"/>'


def circle(y, radius, fill, extra=""):
    return f'<circle cx="{CENTRE_X}" cy="{y}" r="{radius}" fill="{fill}"{extra}/>'


def faint_square_character_cells_in_the_background_every_third_left_out():
    return [rect(column * CELL_STEP, row * CELL_STEP + CELL_TOP, CELL_SIZE, CELL_SIZE, CELL_LAVENDER,
                 CELL_OPACITIES[column * 2 % 3])
            for column in range(CELL_COLUMNS) for row in range(CELL_ROWS) if (column + row * 2) % 3]


def round_watch_face_that_is_a_c64_screen():
    soft_shadow = circle(CENTRE_Y + SHADOW_DROP, SHADOW_RADIUS, NEAR_BLACK, ' opacity="0.5" filter="url(#soft)"')
    light_blue_border_cut_off_at_the_top_and_bottom_of_the_image = circle(CENTRE_Y, FACE_RADIUS, LIGHT_BLUE)
    dark_violet_screen = circle(CENTRE_Y, FACE_RADIUS - FACE_BORDER, SCREEN_VIOLET)
    return [soft_shadow, light_blue_border_cut_off_at_the_top_and_bottom_of_the_image, dark_violet_screen]


def app_name_in_three_lines_like_typed_text():
    return [text(LINE_START, baseline, size, word, 700)
            for word, (baseline, size) in zip(title(), NAME_LINES, strict=True)]


def signature_in_the_line_below():
    return text(SIGNATURE_START, SIGNATURE_BASELINE, SIGNATURE_SIZE, SIGNATURE, 500)


def block_cursor_after_the_signature():
    return rect(CURSOR_LEFT, CURSOR_TOP, CURSOR_SIZE, CURSOR_SIZE, LIGHT_BLUE)


def scene():
    return [
        *faint_square_character_cells_in_the_background_every_third_left_out(),
        *round_watch_face_that_is_a_c64_screen(),
        *app_name_in_three_lines_like_typed_text(),
        signature_in_the_line_below(),
        block_cursor_after_the_signature(),
    ]


def violet_ground_lighter_at_the_top_left(width, height):
    return rect(0, 0, width, height, "url(#ground)")


def graphic(width, height, margin):
    scale = height / SCENE_HEIGHT
    shift = (width - SCENE_WIDTH * scale) / 2
    left, right = LINE_START * scale + shift, NAME_END * scale + shift
    top, bottom = NAME_TOP * scale, (CURSOR_TOP + CURSOR_SIZE) * scale
    if left < width * margin or right > width * (1 - margin) or top < height * margin or bottom > height * (1 - margin):
        sys.exit(f"The name or the signature reaches into the margin of the {width}x{height} image")
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        '<linearGradient id="ground" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{LIGHT_VIOLET}"/><stop offset="1" stop-color="{DARK_VIOLET}"/></linearGradient>',
        '<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="14"/></filter>',
        "</defs>",
        violet_ground_lighter_at_the_top_left(width, height),
        f'<g transform="translate({shift} 0) scale({scale})">',
        *scene(),
        "</g>",
        "</svg>",
    ]) + "\n"


def font_environment(folder):
    configuration = os.path.join(folder, "fonts.conf")
    with open(configuration, "w", encoding="utf-8") as target:
        target.write('<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig>'
                     f'<dir>{FONTS}</dir><cachedir>{os.path.join(folder, "cache")}</cachedir></fontconfig>')
    return dict(os.environ, FONTCONFIG_FILE=configuration, PANGOCAIRO_BACKEND="fc")


def write(root, path, width, height, margin):
    png = os.path.join(root, path)
    os.makedirs(os.path.dirname(png), exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        source, rendered = os.path.join(folder, "graphic.svg"), os.path.join(folder, "graphic.png")
        with open(source, "w", encoding="utf-8", newline="\n") as target:
            target.write(graphic(width, height, margin))
        subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height), "-o", rendered, source],
                       check=True, env=font_environment(folder))
        subprocess.run(["magick", rendered, "-strip", "-alpha", "off", "PNG24:" + png], check=True)
    print("wrote " + path.replace(os.sep, "/"))


def main(root):
    write(root, FEATURE_GRAPHIC, 1024, 500, PLAY_CUTOFF)
    write(root, GITHUB_PREVIEW, 1280, 640, PREVIEW_MARGIN)


main(sys.argv[1] if len(sys.argv) > 1 else ROOT)
