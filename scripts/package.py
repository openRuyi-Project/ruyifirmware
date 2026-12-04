#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Package verified firmware images and the selected board's documentation."""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def publish(staged, output):
    # Serialize replacements of output directories in the same parent.
    parent = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(parent, fcntl.LOCK_EX)
        if not output.exists():
            staged.rename(output)
            return
        previous = output / 'SHA256SUMS'
        known = set()
        if previous.is_symlink():
            raise ValueError('unexpected symlink for package manifest')
        if previous.is_file():
            for line in previous.read_text().splitlines():
                checksum, name = line.split('  ', 1)
                if len(checksum) != 64 or Path(name).name != name:
                    raise ValueError('invalid previous package manifest')
                known.add(name)
            known.add(previous.name)
        unexpected = {p.name for p in output.iterdir()
                      if p.name not in known or not stat.S_ISREG(p.lstat().st_mode)}
        if unexpected:
            raise ValueError('unexpected package files: ' + ', '.join(sorted(unexpected)))

        # Linux renameat2 exchanges two directory names in one operation.
        # After the exchange the temporary directory owns the old package.
        exchange = ctypes.CDLL(None, use_errno=True).renameat2
        exchange.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                             ctypes.c_char_p, ctypes.c_uint]
        rename_exchange = 2
        if exchange(parent, os.fsencode(staged), parent, os.fsencode(output), rename_exchange):
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(output))
    finally:
        os.close(parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('extra', nargs='*', type=Path)
    parser.add_argument('--board-docs-only', action='store_true',
                        help='omit the common Ruyi guides')
    args = parser.parse_args()
    build, output = args.build.resolve(), args.output.resolve()
    checks = json.loads((build / 'image-checks.json').read_text())
    board = checks['board']
    if Path(board).name != board or not (ROOT / 'docs' / board).is_dir():
        raise ValueError('unknown board documentation')
    files = {}
    for name in checks['images']:
        if Path(name).name != name:
            raise ValueError('invalid image filename')
        source = build / name
        files[name] = source
    for name in ('image-checks.json', 'source-revisions.txt', 'build-options.txt',
                 'submodules.txt', 'toolchain.txt'):
        files[name] = build / name
    board_guides = {'k3': ('EC.txt',), 'p550': ('pcie-power.md',)}
    for name in ('README.md', 'INSTALL.txt', *board_guides.get(board, ())):
        files[name] = ROOT / 'docs' / board / name
    guides = []
    if not args.board_docs_only:
        guides = [ROOT / 'docs/linux-issues.md', ROOT / 'docs/settings.md', ROOT / 'docs/display-testing.md']
    for source in (*guides, *args.extra):
        if source.name in files:
            raise ValueError('duplicate package filename: ' + source.name)
        files[source.name] = source
    options = dict(line.split('=', 1) for line in files['build-options.txt'].read_text().splitlines())
    if options['X64EMU_ENABLE'] == 'TRUE':
        files.setdefault('amd-gop.json', build / 'amd-gop.json')
    elif 'amd-gop.json' in files:
        raise ValueError('AMD GOP manifest supplied for a build without driver emulation')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.package-') as work:
        staged = Path(work) / 'package'
        staged.mkdir()
        for name, source in files.items():
            shutil.copy2(source, staged / name)
        readme = staged / 'README.md'
        readme.write_text(readme.read_text().replace('../linux-issues.md', 'linux-issues.md')
                         .replace('../settings.md', 'settings.md')
                         .replace('../display-testing.md', 'display-testing.md'))
        defaults = staged / 'settings.md'
        if 'settings.md' in files:
            text = defaults.read_text()
            for other in ('k3', 'unmatched', 'p550', 'megrez', 'starpro64'):
                target = 'INSTALL.txt' if other == board else (
                    'https://github.com/openRuyi-Project/ruyifirmware/blob/ruyi/docs/'
                    + other + '/INSTALL.txt')
                text = text.replace('](' + other + '/INSTALL.txt)', '](' + target + ')')
            defaults.write_text(text)
        (staged / 'build-revision.txt').write_text(subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True))
        names = set(files) | {'build-revision.txt'}
        sums = []
        for name in sorted(names):
            path = staged / name
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if name in checks['images']:
                expected = checks['images'][name]
                if path.stat().st_size != expected['size'] or digest != expected['sha256']:
                    raise ValueError(f'{name} changed after verification')
            sums.append(f'{digest}  {name}\n')
        (staged / 'SHA256SUMS').write_text(''.join(sums))
        publish(staged, output)
    print(output)


if __name__ == '__main__':
    main()
