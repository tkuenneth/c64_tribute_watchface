import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"

BORDER = "#ff6c5eb5"
PAPER = "#ff352879"
INK = "#ff6c5eb5"
AMBIENT_INK = "#ffffffff"
CANVAS = 450
USABLE = 400
BLINK = "(([UTC_TIMESTAMP] % 666) &lt; 333) ? 255 : 0"
LOCALES = {"": "values", "de": "values-de"}
DAY_OF_MONTH_CELLS = 3


def weekday_names(folder):
    text = (RES / folder / "strings.xml").read_text(encoding="utf-8")
    found = re.findall(r'<string name="weekday_(\d)">([^<]*)</string>', text)
    return [name for _, name in sorted(found, key=lambda pair: int(pair[0]))]


DATE_CELLS = {
    language: max(len(name) for name in weekday_names(folder)) + DAY_OF_MONTH_CELLS
    for language, folder in LOCALES.items()
}
WEEKDAYS = len(weekday_names(LOCALES[""]))


def cells_row(cells_time, ampm):
    return cells_time + (3 if ampm else 0)


def widest_row(cells_time, ampm, with_date, language=""):
    return max(cells_row(cells_time, ampm), DATE_CELLS[language] if with_date else 0)


def size_for(ampm, secs, with_date):
    widest = max(widest_row(8 if secs else 5, ampm, with_date, language)
                 for language in DATE_CELLS)
    return (USABLE // widest) if widest > 5 else 80


def block_x(cells_time, ampm, with_date, size, language=""):
    return (CANVAS - widest_row(cells_time, ampm, with_date, language) * size) // 2


def date_part(indent, x, y, size, ink, upper, day):
    pad = " " * indent
    step = 4 if upper else 3
    lines = [f'{pad}<PartText x="{x}" y="{y}" width="{max(DATE_CELLS.values()) * size}" height="{size}">',
             f'{pad}    <Text align="START">',
             f'{pad}        <Font family="petme64" size="{size}" color="{ink}">']
    if upper:
        lines.append(f'{pad}            <Upper>')
    lines.append(f'{pad}{"    " * step}<Template>%s %d'
                 f'<Parameter expression="weekday_{day}" />'
                 f'<Parameter expression="[DAY]" /></Template>')
    if upper:
        lines.append(f'{pad}            </Upper>')
    lines += [f'{pad}        </Font>', f'{pad}    </Text>', f'{pad}</PartText>']
    return "\n".join(lines)


def weekday_branches(indent, x, y, size, ink, upper, day=1):
    pad = " " * indent
    if day == WEEKDAYS:
        return date_part(indent, x, y, size, ink, upper, day)
    return "\n".join([
        f'{pad}<Condition>',
        f'{pad}    <Expressions>',
        f'{pad}        <Expression name="weekday_is_{day}">'
        f'<![CDATA[[DAY_OF_WEEK] == {day}]]></Expression>',
        f'{pad}    </Expressions>',
        f'{pad}    <Compare expression="weekday_is_{day}">',
        date_part(indent + 8, x, y, size, ink, upper, day),
        f'{pad}    </Compare>',
        f'{pad}    <Default>',
        weekday_branches(indent + 8, x, y, size, ink, upper, day + 1),
        f'{pad}    </Default>',
        f'{pad}</Condition>',
    ])


def recentre_transform(cells_time, ampm, with_date, size):
    home = block_x(cells_time, ampm, with_date, size)
    shifts = {}
    for language in DATE_CELLS:
        if not language:
            continue
        shift = block_x(cells_time, ampm, with_date, size, language) - home
        if shift:
            shifts[language] = shift
    if not shifts:
        return None
    value = "0"
    for language, shift in sorted(shifts.items()):
        value = (f'subText([LANGUAGE_LOCALE_NAME], 0, 2) == &quot;{language}&quot;'
                 f' ? {shift} : {value}')
    return f'<Transform target="x" value="{value}" />'


def leaf(size, cells_time, with_date, ampm, ink, cursor, ind, label):
    x = block_x(cells_time, ampm, with_date, size)
    block = (2 if with_date else 1) * size
    y_time = (CANVAS - block) // 2
    y_date = y_time + size
    y_cursor = y_time + block
    w_time = cells_time * size
    fmt = "hh:mm:ss" if cells_time == 8 else "hh:mm"
    hour_format = "12" if ampm else "24"
    marker_x = x + (cells_time + 1) * size
    o = []

    clock = [
        '<DigitalClock x="%d" y="%d" width="%d" height="%d">' % (x, y_time, w_time, size),
        '    <TimeText format="%s" hourFormat="%s" align="START"' % (fmt, hour_format),
        '        x="0" y="0" width="%d" height="%d">' % (w_time, size),
        '        <Font family="petme64" size="%d" color="%s" />' % (size, ink),
        '    </TimeText>',
        '</DigitalClock>',
    ]
    if ampm:
        o.append('<Group name="%s_clock" x="0" y="0" width="%d" height="%d">' % (label, CANVAS, CANVAS))
        o += ["    " + line for line in clock]
        o.append('    <Transform target="x" value="[AMPM_POSITION] == 0 ? %d : 0" />' % (3 * size))
        o.append('</Group>')
        o.append('<PartText x="%d" y="%d" width="%d" height="%d">' % (marker_x, y_time, 2 * size, size))
        o.append('    <Text align="START">')
        o.append('        <Font family="petme64" size="%d" color="%s">' % (size, ink))
        o.append('            <Template>%s<Parameter expression="[AMPM_STRING]" /></Template>')
        o.append('        </Font>')
        o.append('    </Text>')
        o.append('    <Transform target="x" value="[AMPM_POSITION] == 0 ? %d : %d" />' % (x, marker_x))
        o.append('</PartText>')
    else:
        o += clock

    if with_date:
        o.append('<Condition>')
        o.append('    <Expressions>')
        o.append('        <Expression name="as_upper"><![CDATA[[CONFIGURATION.uppercase] == "TRUE"]]></Expression>')
        o.append('    </Expressions>')
        for tag, attr, upper in (("Compare", ' expression="as_upper"', True), ("Default", "", False)):
            o.append('    <%s%s>' % (tag, attr))
            o.append(weekday_branches(8, x, y_date, size, ink, upper))
            o.append('    </%s>' % tag)
        o.append('</Condition>')

    if cursor:
        o.append('<PartText x="%d" y="%d" width="%d" height="%d" alpha="255">' % (x, y_cursor, size, size))
        o.append('    <Text align="START">')
        o.append('        <Font family="petme64" size="%d" color="%s">█</Font>' % (size, ink))
        o.append('    </Text>')
        o.append('    <Transform target="alpha" value="%s" />' % BLINK)
        o.append('</PartText>')

    if with_date:
        transform = recentre_transform(cells_time, ampm, with_date, size)
        if transform:
            o.append(transform)

    p = " " * ind
    return "\n".join(p + line if line else line for line in "\n".join(o).splitlines())


def condition(name, expr, when_true, when_false, ind, label):
    p = " " * ind
    return "\n".join([
        p + '<Condition>',
        p + '    <Expressions>',
        p + '        <Expression name="%s"><![CDATA[%s]]></Expression>' % (name, expr),
        p + '    </Expressions>',
        p + '    <Compare expression="%s">' % name,
        p + '        <Group name="%s_yes" x="0" y="0" width="450" height="450">' % label,
        when_true,
        p + '        </Group>',
        p + '    </Compare>',
        p + '    <Default>',
        p + '        <Group name="%s_no" x="0" y="0" width="450" height="450">' % label,
        when_false,
        p + '        </Group>',
        p + '    </Default>',
        p + '</Condition>'])


def hour_branch(ampm, ink, cursor, ind, label):
    inner = ind + 12
    branches = {}
    for secs in (True, False):
        cells = 8 if secs else 5
        tag = "%s_%s" % (label, "secs" if secs else "nosecs")
        branches[secs] = condition(
            "with_date", '[CONFIGURATION.date] == "TRUE"',
            leaf(size_for(ampm, secs, True), cells, True, ampm, ink, cursor, inner + 12, tag + "_date"),
            leaf(size_for(ampm, secs, False), cells, False, ampm, ink, cursor, inner + 12, tag + "_plain"),
            inner, tag)
    return condition("with_seconds", '[CONFIGURATION.seconds] == "TRUE"',
                     branches[True], branches[False], ind, label)


def tree(ink, cursor, ind, label):
    return condition("is_24_hour", "[IS_24_HOUR_MODE]",
                     hour_branch(False, ink, cursor, ind + 12, label + "_24h"),
                     hour_branch(True, ink, cursor, ind + 12, label + "_12h"), ind, label)


HEAD = '''<?xml version="1.0"?>
<WatchFace width="450" height="450"CLIP>
    <Metadata key="CLOCK_TYPE" value="DIGITAL" />
    <Metadata key="PREVIEW_TIME" value="10:08:32" />
    <UserConfigurations>
        <ListConfiguration id="seconds" displayName="@string/config_seconds"
            screenReaderText="@string/config_seconds" defaultValue="FALSE">
            <ListOption id="TRUE" displayName="@string/config_seconds_show" />
            <ListOption id="FALSE" displayName="@string/config_seconds_hide" />
        </ListConfiguration>
        <ListConfiguration id="date" displayName="@string/config_date"
            screenReaderText="@string/config_date" defaultValue="FALSE">
            <ListOption id="TRUE" displayName="@string/config_date_show" />
            <ListOption id="FALSE" displayName="@string/config_date_hide" />
        </ListConfiguration>
        <ListConfiguration id="uppercase" displayName="@string/config_uppercase"
            screenReaderText="@string/config_uppercase" defaultValue="FALSE">
            <ListOption id="TRUE" displayName="@string/config_uppercase_only" />
            <ListOption id="FALSE" displayName="@string/config_uppercase_mixed" />
        </ListConfiguration>
    </UserConfigurations>
    <Scene backgroundColor="#ff000000">
        <Group name="interactive" x="0" y="0" width="450" height="450" alpha="255">
            <PartDraw x="0" y="0" width="450" height="450">
                <Rectangle x="0" y="0" width="450" height="450">
                    <Fill color="BORDER_COLOR" />
                </Rectangle>
            </PartDraw>
            <PartDraw x="0" y="0" width="450" height="450">
FRAME
            </PartDraw>
'''

TAIL = '''            <Variant mode="AMBIENT" target="alpha" value="0" />
        </Group>
        <Group name="ambient" x="0" y="0" width="450" height="450" alpha="0">
AMBIENT_TREE
            <Variant mode="AMBIENT" target="alpha" value="255" />
        </Group>
    </Scene>
</WatchFace>
'''

ROUND_FRAME = '''                <Ellipse x="11" y="11" width="428" height="428">
                    <Fill color="PAPER_COLOR" />
                </Ellipse>'''
SQUARE_FRAME = '''                <Rectangle x="22" y="22" width="405" height="405">
                    <Fill color="PAPER_COLOR" />
                </Rectangle>'''


def document(frame):
    clip = '' if frame is ROUND_FRAME else ' clipShape="RECTANGLE"'
    return (HEAD.replace("CLIP", clip).replace("BORDER_COLOR", BORDER)
            .replace("FRAME", frame.replace("PAPER_COLOR", PAPER))
            + tree(INK, True, 12, "day") + "\n"
            + TAIL.replace("AMBIENT_TREE", tree(AMBIENT_INK, False, 12, "night")))


for name, frame in (("watchface_round", ROUND_FRAME), ("watchface_square", SQUARE_FRAME)):
    path = RES / "raw" / (name + ".xml")
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write(document(frame))
    print("wrote %s" % path.relative_to(ROOT))

for language, cells in sorted(DATE_CELLS.items()):
    print("date is %d cells in %s" % (cells, LOCALES[language]))
for ampm in (False, True):
    for secs in (False, True):
        for with_date in (False, True):
            size = size_for(ampm, secs, with_date)
            cells = 8 if secs else 5
            line = "  %s seconds=%-5s date=%-5s size %2d" % (
                "12h" if ampm else "24h", secs, with_date, size)
            for language in sorted(DATE_CELLS):
                line += "   x(%s) %3d" % (language or "en",
                                          block_x(cells, ampm, with_date, size, language))
            print(line)
