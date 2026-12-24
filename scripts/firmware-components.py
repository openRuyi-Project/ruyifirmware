#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Identify the firmware components shown on the Setup front page."""
import argparse
from fnmatch import fnmatchcase
import re
import subprocess
from pathlib import Path

EDK2 = ('edk2', 'https://github.com/tianocore/edk2.git', 'edk2-stable' + '[0-9]' * 6)
COREBOOT = ('coreboot', 'https://github.com/coreboot/coreboot.git', '[0-9][0-9].[0-9][0-9]')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()


def fetch_base_tag(repo, upstream, pattern):
    # Downstream forks need not publish upstream tags. Match the
    # checked-out history against the upstream refs, including annotated tags.
    refs = git(repo, 'ls-remote', '--tags', upstream, 'refs/tags/' + pattern + '*')
    tags = {}
    for line in refs.splitlines():
        oid, ref = line.split()
        tag = ref.removeprefix('refs/tags/').removesuffix('^{}')
        if fnmatchcase(tag, pattern):
            tags[oid] = tag
    if not tags:
        raise SystemExit(f'No release tags matching {pattern} at {upstream}')

    head = git(repo, 'rev-parse', 'HEAD')
    depth = 64
    previous = ''
    while True:
        history = git(repo, 'rev-list', '--first-parent', head)
        for oid in history.splitlines():
            if oid in tags:
                tag = 'refs/tags/' + tags[oid]
                git(repo, 'fetch', '--no-tags', '--no-recurse-submodules', upstream, tag + ':' + tag)
                return
        if history == previous or git(repo, 'rev-parse', '--is-shallow-repository') != 'true':
            return
        previous = history
        git(repo, 'fetch', '--deepen=' + str(depth), '--no-tags', '--no-recurse-submodules', 'origin', head)
        depth *= 2


def base_version(sources, component, fetch):
    name, upstream, pattern = component
    repo = (sources / name).resolve()
    if Path(git(repo, 'rev-parse', '--show-toplevel')).resolve() != repo:
        raise SystemExit(f'{repo} is not a {name} checkout')
    if fetch:
        fetch_base_tag(repo, upstream, pattern)
    version = git(repo, 'describe', '--tags', '--first-parent', '--match', pattern,
                  '--abbrev=0', '--always', 'HEAD')
    if fnmatchcase(version, pattern):
        return version
    return git(repo, 'rev-parse', '--short=12', 'HEAD')


def opensbi_version(sources):
    header = sources / 'opensbi/include/sbi/sbi_version.h'
    fields = dict(re.findall(r'^#define[ \t]+OPENSBI_VERSION_(MAJOR|MINOR)[ \t]+([0-9]+)\b',
                             header.read_text(), re.MULTILINE))
    if not {'MAJOR', 'MINOR'} <= fields.keys():
        raise SystemExit(f'Cannot determine OpenSBI version from {header}')
    return fields['MAJOR'] + '.' + fields['MINOR']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path)
    parser.add_argument('--fetch', action='store_true', help='fetch upstream release tags during preparation')
    args = parser.parse_args()
    edk2 = base_version(args.sources, EDK2, args.fetch)
    coreboot = base_version(args.sources, COREBOOT, args.fetch)
    opensbi = opensbi_version(args.sources)
    print('EDK2_VERSION=EDK II ' + edk2.removeprefix('edk2-'))
    print(f'FIRMWARE_COMPONENTS=EDK2 {edk2.removeprefix("edk2-stable")} / '
          f'coreboot {coreboot} / OpenSBI {opensbi}')


if __name__ == '__main__':
    main()
