#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path

from apply_patches import PATCHES
from package_bundle import LIBRARY, MESA_URL, adrenotools_meta, fail, flat_license_name, license_files, verify, write_zip

PREFIX = 'Turnip-A730-v'
# Variant: (directory under out/, end of the package name, end of the driver name)
VARIANTS = {
    'lto': ('a730-lto', '', ''),
    'lto-nopgo': ('a730-lto', '-noPGO', ' (no PGO)'),
    'nolto': ('a730', '-noLTO', ' (no LTO)'),
    'nolto-nopgo': ('a730', '-noLTO-noPGO', ' (no LTO, no PGO)'),
}


def mesa_commit():
    return (PATCHES / 'a730' / 'mesa-commit').read_text().strip()


def package_name(version, variant):
    return f'{PREFIX}{version}{VARIANTS[variant][1]}.zip'


def a730_files(version, mesa_version, library, api, licenses, repo, recipe, variant='lto'):
    commit = mesa_commit()
    meta = adrenotools_meta(f'Turnip A730 v{version}{VARIANTS[variant][2]}',
                            f'Turnip for Adreno 730 (Snapdragon 8/8+ Gen 1), Mesa {mesa_version} ({commit[:10]})',
                            version, api, author='quickfid')
    meta['supportsQueryWaitSkip'] = True
    meta['supportsHostPtrImport'] = True
    lto_str = 'with' if variant.startswith('lto') else 'without'
    pgo_str = 'without' if variant.endswith('-nopgo') else 'with'
    notice = f'''{PREFIX}{version}{VARIANTS[variant][1]}

Turnip, the Mesa freedreno Vulkan driver, for Adreno 730, built from Mesa {mesa_version} at {commit}
with the Turnip A730 patch series (patches/a730/series.json), {lto_str} link-time optimization and {pgo_str} PGO.

Source: Mesa at {MESA_URL}/-/tree/{commit}
and the patches and build scripts at https://github.com/{repo}/tree/{recipe}

Licenses: Mesa is under the MIT license, with the exceptions its files name; its license texts are in
the LICENSE-mesa-* files. The patch set is distributed under the GNU General Public License version 3
({flat_license_name('LICENSES/GPL-3.0.txt')}), and so is this driver.
'''
    files = {'meta.json': (json.dumps(meta, indent=2) + '\n').encode(), LIBRARY: library, 'NOTICE': notice.encode(),
             **{flat_license_name(name): data for name, data in licenses.items()}}
    nested = [name for name in files if '/' in name]
    if nested:
        fail(f'package entries must sit at the zip root: {", ".join(nested)}')
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--version', required=True)
    parser.add_argument('--mesa-src', type=Path, required=True)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--recipe', required=True)
    parser.add_argument('--variant', choices=VARIANTS, default='lto')
    parser.add_argument('--out', type=Path, default=Path('out'))
    parser.add_argument('--dist', type=Path, default=Path('dist'))
    args = parser.parse_args()
    if not re.fullmatch(r'\d+\.\d+(?:\.\d+)?', args.version):
        fail(f'bad version {args.version}')
    source = args.out / VARIANTS[args.variant][0]
    built_from = (source / 'mesa-commit').read_text().strip()
    if built_from != mesa_commit():
        fail(f'a730 was built from Mesa {built_from}, expected {mesa_commit()}')
    digest, api = verify('android', source / LIBRARY)
    mesa_version = (args.mesa_src / 'VERSION').read_text().strip()
    args.dist.mkdir(parents=True, exist_ok=True)
    package = args.dist / package_name(args.version, args.variant)
    write_zip(package, a730_files(args.version, mesa_version, (source / LIBRARY).read_bytes(), api,
                                  license_files(args.mesa_src), args.repo, args.recipe, args.variant))
    print(f'{package} minApi {api}, library sha256 {digest}')


if __name__ == '__main__':
    main()
