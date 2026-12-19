#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prepare a pinned SpacemiT K1 LPDDR4 training array for the SRAM build."""
import argparse
import hashlib
from pathlib import Path
import re
from urllib.request import urlopen

REVISION = '7373eca5113a25b1b301f03b11f10839d80116bb'
SOURCE = 'drivers/ddr/spacemit/k1x/ddr_init_asic.h'
URL = f'https://raw.githubusercontent.com/spacemit-com/uboot-2022.10/{REVISION}/{SOURCE}'
SIZE = 19416
SHA256 = '1a9d81dd0f83bd415575577b81aa12666520acccb43215d3262db18e1d49f57e'
ARRAY = re.compile(rb'static\s+const\s+unsigned\s+char\s+lpddr4_training_img\s*'
                   rb'\[\s*\]\s*=\s*\{([^{}]*)\}\s*;')


def extract(source):
    arrays = ARRAY.findall(source)
    if len(arrays) != 1:
        raise ValueError('Expected exactly one lpddr4_training_img initializer')
    tokens = arrays[0].strip().removesuffix(b',').split(b',')
    if len(tokens) != SIZE or any(not re.fullmatch(rb'0x[0-9a-fA-F]{2}', t.strip()) for t in tokens):
        raise ValueError('Invalid K1 training byte array')
    data = bytes(int(t, 16) for t in tokens)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('K1 training data SHA256 mismatch')
    return data


def header(data):
    lines = [f'/* Generated from {URL} */', f'/* SHA256 {SHA256} */',
             '#ifndef K1_TRAINING_H', '#define K1_TRAINING_H',
             'static const unsigned char lpddr4_training_img[] = {']
    for i in range(0, len(data), 12):
        lines.append('\t' + ', '.join(f'0x{byte:02x}' for byte in data[i:i + 12]) + ',')
    return '\n'.join(lines + ['};', '#endif', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Local copy of ddr_init_asic.h')
    parser.add_argument('--output', type=Path, required=True, help='Generated k1_training.h')
    args = parser.parse_args()
    try:
        if args.output.is_symlink() or (args.output.exists() and not args.output.is_file()):
            raise ValueError('Output must be a regular file')
        if args.source:
            if not args.source.is_file():
                raise ValueError('Expected a regular source file')
            if args.output.exists() and args.output.samefile(args.source):
                raise ValueError('Input and output paths must differ')
            source = args.source.read_bytes()
        else:
            with urlopen(URL, timeout=30) as response:
                source = response.read(1024 * 1024)
        data = extract(source)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(header(data), encoding='ascii')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'{args.output}: {len(data)} training bytes, SHA256 {SHA256}')


if __name__ == '__main__':
    main()
