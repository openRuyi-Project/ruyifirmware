#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Identify a RuyiFirmware build by its release tag and main repository commit."""
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
# Fastboot's 60-byte INFO payload also carries "version-bootloader: ".
RELEASE = re.compile(r'[0-9]{8}(?:[.-][0-9]{1,3})?')


def git(*args):
    return subprocess.check_output(['git', '-C', ROOT, *args], text=True).strip()


def release_tag(revision):
    if os.environ.get('GITHUB_REF_TYPE') == 'tag' and os.environ.get('GITHUB_SHA') == revision:
        # A tag workflow can check out just the commit, without local tag refs.
        tag = os.environ.get('GITHUB_REF_NAME', '')
        return tag if RELEASE.fullmatch(tag) else None
    tags = git('tag', '--points-at', revision, '--sort=-version:refname')
    return next((tag for tag in tags.splitlines() if RELEASE.fullmatch(tag)), None)


def main():
    revision = git('rev-parse', 'HEAD')
    tag = release_tag(revision)
    print(os.environ.get('FIRMWARE_VER') or f"RuyiFirmware {tag or 'dev'} ({revision[:12]})")


if __name__ == '__main__':
    main()
