#!/usr/bin/env python3
"""Draws the two living pictures of the profile: the build log and the guest rack.

Runs in GitHub Actions (.github/workflows/profile.yml) with the standard library only.
Both are photographs taken twice, with every light off and with every light on. This
script decides which lights are on. The photographs and the corners of every pad and
slot are in assets/base/, everything else in assets/ is static.

log.svg     a step sequencer: every column is a week, every pad is a day
guests.svg  a rack: every module that is plugged in is a visitor from data/guests.json

GitHub tells the workflow about private work only while "Include private contributions
on my profile" is on. When it is off, the live numbers would miss nearly everything, so
the pads show scripts/activity-snapshot.json, with its own dates written above them.

Local test, without the network:  python3 scripts/draw.py --snapshot
"""
import base64
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = ROOT / 'assets' / 'base'
OUT = pathlib.Path(os.environ.get('OUT_DIR', 'dist'))
LOGIN = os.environ.get('GH_LOGIN', '19Admin96')
INK, SOFT, BACK = '#f1fff7', '#9fc4b0', '#000000'
LIGHT = (0, .20, .42, .68, 1)     # how bright a pad is: no work, then four steps up
SWEEP = 6.4                       # seconds in which the playhead crosses the pads

QUERY = '''query($login:String!){ user(login:$login){ contributionsCollection{
  restrictedContributionsCount
  contributionCalendar{ weeks{ contributionDays{ date contributionCount } } }
} } }'''


# ---- shared -------------------------------------------------------------------------

def photo(name):
    data = base64.b64encode((BASE / f'{name}.webp').read_bytes()).decode()
    return f'data:image/webp;base64,{data}'


def text(x, y, value, size, color=INK, font='O', anchor='start', extra=''):
    return (f'<text x="{x:g}" y="{y:g}" fill="{color}" font-family="{font},Segoe UI,sans-serif" '
            f'font-size="{size:g}" text-anchor="{anchor}" {extra}>{value}</text>')


def shape(corners, grow=0.0):
    """Four corners as a polygon, pushed outwards from the middle by `grow` pixels."""
    cx = sum(x for x, _ in corners) / 4
    cy = sum(y for _, y in corners) / 4
    return ' '.join(f'{x + (grow if x > cx else -grow):.1f},{y + (grow if y > cy else -grow):.1f}'
                    for x, y in corners)


def page(width, height, title, css, defs, body):
    # The pictures stand on each other without a gap. Where an edge falls between two pixels a
    # browser draws it half transparent, so the edges are painted black several times first.
    edges = f'<path fill="{BACK}" d="M0 0h{width}v4h-{width}zM0 {height - 4}h{width}v4h-{width}z"/>' * 9
    x = (700 if width > 1000 else 740) - 7  # the cable crosses both edges here
    edges += f'<path fill="#066c38" d="M{x} 0h14v4h-14zM{x} {height - 4}h14v4h-14z"/>' * 9
    size = (846, round(height * 846 / width)) if width > 1000 else (width, height)
    fonts = (ROOT / 'scripts' / 'fonts.css').read_text(encoding='utf-8')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{size[0]}" '
            f'height="{size[1]}" preserveAspectRatio="none" role="img" aria-label="{title}"><title>{title}</title><style>{fonts}{css}'
            f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<defs>{defs}</defs><rect width="{width}" height="{height}" fill="{BACK}"/>{edges}'
            f'<g style="isolation:isolate">{body}</g></svg>')


# ---- the build log --------------------------------------------------------------------

def fetch():
    """Every day of the last year as (date, count), or None if private work is hidden."""
    request = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': QUERY, 'variables': {'login': LOGIN}}).encode(),
        headers={'Authorization': f'bearer {os.environ["GITHUB_TOKEN"]}',
                 'Content-Type': 'application/json', 'User-Agent': 'profile-pictures'})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get('errors'):
        raise SystemExit(f'GraphQL error: {data["errors"]}')
    found = data['data']['user']['contributionsCollection']
    if not found['restrictedContributionsCount']:
        return None
    return sorted((day['date'], day['contributionCount'])
                  for week in found['contributionCalendar']['weeks'] for day in week['contributionDays'])


def snapshot():
    saved = json.loads((ROOT / 'scripts' / 'activity-snapshot.json').read_text(encoding='utf-8'))
    return [tuple(day) for day in saved['days']]


def last_weeks(days, limit):
    """Groups the days into weeks that start on Sunday and keeps the last `limit` of them."""
    weeks = {}
    for date, count in days:
        date = dt.date.fromisoformat(date)
        weekday = (date.weekday() + 1) % 7
        weeks.setdefault(date - dt.timedelta(days=weekday), []).append((date, weekday, count))
    return [weeks[start] for start in sorted(weeks)][-limit:]


def step(count, peak):
    """0 for a day off, then 1 to 4 by the square root, so that a quiet day still shows."""
    return 0 if not count else 1 + min(3, int((count / peak) ** .5 * 4))


def build_log(days, kind):
    place = json.loads((BASE / f'log-{kind}.json').read_text(encoding='utf-8'))
    width, height = place['size']
    spots = {(column, row): corners for column, row, corners in place['cells']}
    columns = 1 + max(column for column, _ in spots)
    weeks = last_weeks(days, columns)
    total = sum(count for week in weeks for _, _, count in week)
    peak = max([count for week in weeks for _, _, count in week] + [1])
    first, last = weeks[0][0][0], weeks[-1][-1][0]
    span = f'{first.day} {first:%B} to {last.day} {last:%B} {last.year}'
    title = f'{total:,} contributions, {span}. Every column is a week, every pad is a day.'

    lit = glow = flash = ''
    for index, week in enumerate(weeks):
        beat = ''
        for _, weekday, count in week:
            level = LIGHT[step(count, peak)]
            corners = spots[index, weekday]
            if level:
                lit += f'<polygon points="{shape(corners, 1)}" fill="#fff" fill-opacity="{level}"/>'
                glow += f'<polygon points="{shape(corners)}" fill="#2ee67f" fill-opacity="{level * .8:.2f}"/>'
            beat += f'<polygon points="{shape(corners, -1.5)}" fill="#7dffb8" fill-opacity="{.10 + level * .75:.2f}"/>'
        flash += f'<g class="beat" style="animation-delay:{index * SWEEP / (columns + 3):.2f}s">{beat}</g>'
    css = (f'.beat{{opacity:0;animation:beat {SWEEP}s linear infinite}}'
           '@keyframes beat{0%{opacity:0}1.6%{opacity:1}13%{opacity:0}100%{opacity:0}}'
           '.glow{mix-blend-mode:screen}')
    defs = (f'<mask id="lit" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">{lit}</mask>'
            '<filter id="soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="13"/></filter>')
    body = (f'<image width="{width}" height="{height}" href="{photo(f"log-{kind}-off")}"/>'
            f'<image width="{width}" height="{height}" href="{photo(f"log-{kind}-on")}" mask="url(#lit)"/>'
            f'<g class="glow" filter="url(#soft)" opacity=".55">{glow}</g><g class="glow">{flash}</g>')
    if kind == 'wide':
        body += (text(64, 104, f'{total:,}', 74, font='U', extra='letter-spacing="-2"')
                 + text(66, 150, f'contributions, {span}', 25, SOFT)
                 + text(1336, 110, 'Every column is a week,', 25, anchor='end')
                 + text(1336, 146, 'every pad is a day.', 25, anchor='end'))
    else:
        body += (text(40, 84, f'{total:,}', 68, font='U', extra='letter-spacing="-2"')
                 + text(42, 126, f'contributions, {span}', 25, SOFT)
                 + text(42, 162, 'Every column is a week, every pad is a day.', 25))
    return page(width, height, title, css, defs, body)


# ---- the guest rack ---------------------------------------------------------------------

# the order in which slots fill up: scattered, so that a few guests already look alive
ORDER = {'wide': [8, 15, 4, 19, 1, 12, 23, 10, 5, 18, 2, 13, 21, 6, 17, 3, 9, 20, 0, 16, 11, 22, 7, 14],
         'phone': [7, 11, 3, 16, 2, 9, 19, 5, 13, 22, 0, 17, 8, 12, 21, 4, 15, 1, 18, 10, 23, 6, 14, 20]}


def name_lines(name):
    """A GitHub name on one or two lines, never wider than eleven letters a line."""
    if len(name) <= 11:
        return [name]
    cut = name.rfind('-', 3, 11) + 1 or min(11, (len(name) + 1) // 2)
    rest = name[cut:]
    return [name[:cut], rest if len(rest) <= 11 else rest[:10] + '…']


def rack(guests, kind):
    place = json.loads((BASE / f'guests-{kind}.json').read_text(encoding='utf-8'))
    width, height = place['size']
    guests = [guest for guest in guests if re.fullmatch(r'[A-Za-z0-9-]{1,39}', guest['login'])]
    order = ORDER[kind]
    taken = {}
    for number, guest in enumerate(guests):         # a newcomer takes the oldest slot
        taken[order[number % len(order)]] = (number, guest['login'])
    count = f'{len(guests)} plugged in so far'
    title = f'Take a slot: open the link, press Create, and a module with your GitHub name lights up here. {count}.'

    old = new = glow = names = ''
    for spot, (number, login) in taken.items():
        outer, inner = place['cells'][spot]
        newest = number == len(guests) - 1
        hole = f'<polygon points="{shape(outer, 1)}"/>'
        old, new = (old, new + hole) if newest else (old + hole, new)
        lines = name_lines(login)
        left, right = inner[0][0], inner[1][0]
        top, bottom = inner[0][1], inner[2][1]
        size = min(27 if len(lines) == 1 else 21, (right - left - 14) / (.6 * max(map(len, lines))))
        middle = (top + bottom) / 2 + size * .35 - (len(lines) - 1) * size * .54
        label = ''.join(text((left + right) / 2, middle + row * size * 1.08, line, size, '#05331f', 'J', 'middle')
                        for row, line in enumerate(lines))
        kindred = ' class="new"' if newest else ''
        glow += f'<polygon{kindred} points="{shape(outer)}" fill="#2ee67f"/>'
        names += f'<g{kindred}>{label}</g>'
    css = ('.new{animation:on 1.7s linear 1s both}@keyframes on{0%,14%,30%{opacity:0}8%,22%{opacity:.8}'
           '40%{opacity:1}55%{opacity:.6}70%,100%{opacity:1}}'
           '.glow{mix-blend-mode:screen;animation:breathe 5s ease-in-out infinite}@keyframes breathe{50%{opacity:.30}}')
    defs = (f'<clipPath id="old">{old}</clipPath><clipPath id="fresh">{new}</clipPath>'
            f'<image id="on" width="{width}" height="{height}" href="{photo(f"guests-{kind}-on")}"/>'
            '<filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="16"/></filter>')
    body = (f'<image width="{width}" height="{height}" href="{photo(f"guests-{kind}-off")}"/>'
            f'<g class="glow" filter="url(#soft)" opacity=".55">{glow}</g>'
            '<g clip-path="url(#old)"><use href="#on"/></g><g class="new"><g clip-path="url(#fresh)"><use href="#on"/></g></g>'
            f'{names}')
    if kind == 'wide':
        body += (text(64, 104, 'Take a slot', 54, font='U', extra='letter-spacing="-1.5"')
                 + text(66, 150, count, 25, SOFT)
                 + text(1336, 104, 'Click, then press Create.', 25, anchor='end')
                 + text(1336, 140, 'A module with your GitHub name lights up here.', 25, SOFT, anchor='end'))
    else:
        body += (text(40, 80, 'Take a slot', 54, font='U', extra='letter-spacing="-1.5"')
                 + text(42, 128, 'Tap, then press Create.', 28)
                 + text(42, 166, 'A module with your GitHub', 28, SOFT) + text(42, 202, 'name lights up here.', 28, SOFT))
    return page(width, height, title, css, defs, body)


def main():
    days = snapshot() if '--snapshot' in sys.argv else fetch()
    if days is None:
        print('Private contributions are hidden on the profile, showing the saved snapshot')
        days = snapshot()
    guests = json.loads((ROOT / 'data' / 'guests.json').read_text(encoding='utf-8'))
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw, data in (('log', build_log, days), ('guests', rack, guests)):
        for kind, suffix in (('wide', ''), ('phone', '-phone')):
            picture = draw(data, kind)
            (OUT / f'{name}{suffix}.svg').write_text(picture, encoding='utf-8')
            # the same picture without movement, for people who switched animation off
            still = picture.replace('</style>', '*{animation:none!important}</style>', 1)
            (OUT / f'{name}{suffix}-still.svg').write_text(still, encoding='utf-8')
            print(f'{name}{suffix}.svg {len(picture) // 1024} KB')


if __name__ == '__main__':
    main()
