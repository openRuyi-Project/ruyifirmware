#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build an SRD3-10 SPI0 image for the SG2044 BootROM and FSBL."""
import argparse
import struct
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('fsbl', 'coreboot', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    fsbl = args.fsbl.read_bytes()
    rom = args.coreboot.read_bytes()
    if not 0 < len(fsbl) <= 0xe00000 - 0x81000 or len(rom) != 0x800000:
        parser.error('boot firmware does not fit the SRD3-10 flash layout')
    # The updater temporarily stores the partition table in the last
    # sector of the bootblock region, immediately before the FMAP.
    if rom[0x1f000:0x20000] != b'\xff' * 4096:
        parser.error('SG2044 bootblock leaves no sector for partition table recovery')
    image = bytearray(b'\xff') * 0x1800000
    entries = (
        (b'fsbl.bin', 0x81000, len(fsbl), 0x7010080000),
        (b'ruyi-vars', 0xe00000, 0x30000, 0),
        (b'zsbl.bin', 0x1000000, len(rom), 0x90000000),
    )
    entry = struct.Struct('<I32sII4xQ')
    for index, fields in enumerate(entries):
        entry.pack_into(image, 0x80000 + index * entry.size, 0x55aa55aa, *fields)
    image[0x81000:0x81000 + len(fsbl)] = fsbl
    image[0x1000000:] = rom
    args.output.write_bytes(image)


if __name__ == '__main__':
    main()
