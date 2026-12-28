#!/usr/bin/env python3
"""Release notes of Turnip-A730: the hand-written part, then every patch of the series."""
import argparse
import re

from apply_patches import PATCHES, series
from package_a730 import mesa_commit, package_name

MESA_URL = 'https://gitlab.freedesktop.org/mesa/mesa'
KINDS = {'perf': 'Меньше работы GPU и CPU', 'render': 'Правильная картинка', 'stable': 'Стабильность'}


def linked(entry):
    origin = re.search(r'\(((?:Mesa|found|ARMSX2|Turnip)[^()]*)\)$', entry['summary'])
    text = entry['ru']
    if not origin:
        return f'- {text}.'
    origin = re.sub(r'^Mesa ([0-9a-f]{10})$', rf'[Mesa \1]({MESA_URL}/-/commit/\1)', origin.group(1))
    origin = re.sub(r'^Mesa MR (\d+), not merged upstream$', rf'[Mesa MR \1]({MESA_URL}/-/merge_requests/\1), ещё не принят', origin)
    origin = re.sub(r'^Mesa MR (\d+) and (\d+), via',
                    rf'Mesa MR [\1]({MESA_URL}/-/merge_requests/\1) и [\2]({MESA_URL}/-/merge_requests/\2),', origin)
    origin = re.sub(r'^Mesa MR (\d+), via', rf'[Mesa MR \1]({MESA_URL}/-/merge_requests/\1),', origin)
    origin = origin.replace('found by Brian Degenhardt, via', 'нашёл Brian Degenhardt,')
    origin = origin.replace('ARMSX2 Turnip by Brian Degenhardt', 'ARMSX2 Turnip')
    origin = origin.replace('Turnip Duo', '[Turnip Duo](https://github.com/chendo24/turnip-adreno722-duo)')
    return f'- {text}. ({origin})'


def notes(version):
    entries = series('a730')
    base = max((e['added_after'] for e in entries if 'added_after' in e), key=lambda v: [int(n) for n in v.split('.')])
    new = [e for e in entries if e.get('added_after') == base]
    old = [e for e in entries if e.get('added_after') != base]
    head = (PATCHES / 'a730' / 'release-notes.md').read_text()
    for key, value in {'VERSION': version,
                       'LTO_ZIP': package_name(version, 'lto'),
                       'NOPGO_ZIP': package_name(version, 'lto-nopgo'),
                       'NOLTO_ZIP': package_name(version, 'nolto'),
                       'NOLTO_NOPGO_ZIP': package_name(version, 'nolto-nopgo'),
                       'MESA': f'[`{mesa_commit()[:10]}`]({MESA_URL}/-/commit/{mesa_commit()})',
                       'NEW': str(len(new)),
                       'BASE': base}.items():
        head = head.replace(f'@{key}@', value)
    lines = [head.rstrip(), '', f'## Новые патчи после v{base}: {len(new)}']
    for kind, title in KINDS.items():
        items = [linked(e) for e in new if e.get('kind') == kind]
        if items:
            lines += ['', f'### {title}', '', *items]
    lines += ['', f'## Уже были в v{base}: {len(old)}', '', *(linked(e) for e in old)]
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', required=True)
    print(notes(parser.parse_args().version), end='')
