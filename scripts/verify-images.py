#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify firmware containers and embedded payloads for a board build."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from k3 import image as k3image
from eic7700 import image as eic7700image
import settings

# UEFI PI firmware-volume header, coreboot payload segments, and DTB header.
FV_HEADER = struct.Struct('<16s16sQ4sIHHHBB')
PAYLOAD_SEGMENT = struct.Struct('>4sIIQII')
DTB_HEADER = struct.Struct('>10I')
DTB_MAGIC = 0xd00dfeed
CBFS_COMPRESS_NONE = 0
CBFS_COMPRESS_LZMA = 1


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def jump_target(data):
    """Decode the signed displacement of a RISC-V JAL x0 instruction."""
    insn = struct.unpack_from('<I', data)[0]
    require(insn & 0xfff == 0x6f, 'missing RISC-V entry jump')
    relative = ((insn >> 31) << 20 | ((insn >> 12) & 0xff) << 12 |
                ((insn >> 20) & 1) << 11 | ((insn >> 21) & 0x3ff) << 1)
    if relative & (1 << 20):
        relative -= 1 << 21
    return relative


def check_fd(fd, size):
    require(len(fd) == size and size >= FV_HEADER.size, 'invalid firmware volume size')
    _, _, length, signature, _, header, _, _, _, _ = FV_HEADER.unpack_from(fd)
    require(signature == b'_FVH' and length == size, 'invalid firmware volume header')
    require(FV_HEADER.size <= header <= size and not header % 2, 'invalid FV header length')
    require(sum(word for (word,) in struct.iter_unpack('<H', fd[:header])) & 0xffff == 0,
            'invalid FV checksum')
    require(header <= jump_target(fd) < size, 'entry jump leaves the FV')


def extract_payload(tool, directory, entry):
    output = directory / 'payload'
    subprocess.run([tool, directory / 'rom', 'extract', '-n', entry,
                    '-U', '-f', output], check=True)
    return output.read_bytes()


def decompress_segment(data, expected_size):
    # cbfstool writes a single LZMA stream with the output size in its header.
    require(len(data) >= 13 and int.from_bytes(data[5:13], 'little') == expected_size,
            'invalid CBFS LZMA size')
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
    try:
        result = decoder.decompress(data, max_length=expected_size + 1)
    except lzma.LZMAError as exc:
        raise ValueError('invalid CBFS LZMA stream') from exc
    require(decoder.eof and not decoder.unused_data, 'incomplete or trailing CBFS LZMA data')
    return result


def check_payload(payload, segments, entry):
    """Compare the CBFS load records with a flat binary or ELF program headers."""
    cursor = (len(segments) + 1) * PAYLOAD_SEGMENT.size
    require(len(payload) >= cursor, 'truncated CBFS payload')
    for index, (kind, address, contents, memory) in enumerate(segments):
        fields = PAYLOAD_SEGMENT.unpack_from(payload, index * PAYLOAD_SEGMENT.size)
        tag, compression, offset, load, size, memsz = fields
        require((tag, load, memsz) == (kind, address, memory), 'payload segment layout mismatch')
        require(offset == cursor and offset + size <= len(payload), 'payload bounds mismatch')
        data = payload[offset:offset + size]
        if compression == CBFS_COMPRESS_LZMA:
            data = decompress_segment(data, len(contents))
        else:
            require(compression == CBFS_COMPRESS_NONE, 'unsupported payload compression')
        require(data == contents, 'payload segment differs from build input')
        cursor += size
    end = PAYLOAD_SEGMENT.unpack_from(payload, len(segments) * PAYLOAD_SEGMENT.size)
    require(end == (b'ENTR', 0, 0, entry, 0, 0), 'invalid entry segment')
    require(cursor == len(payload), 'trailing data in CBFS payload')


def k1_sbi_segments(path, limit):
    from elftools.elf.elffile import ELFFile

    segments = []
    with path.open('rb') as src:
        elf = ELFFile(src)
        require(elf.header.e_entry == 0, 'K1 OpenSBI must start at address zero')
        for ph in elf.iter_segments(type='PT_LOAD'):
            if not ph['p_memsz']:
                continue
            start = ph['p_paddr']
            require(start + ph['p_memsz'] <= limit, 'K1 OpenSBI overlaps EDK2')
            if ph['p_filesz']:
                kind = b'CODE' if ph['p_flags'] & 1 else b'DATA'
            else:
                kind = b'BSS '
            segments.append((kind, start, ph.data(), ph['p_memsz']))
    require(any(tag == b'CODE' and addr == 0 for tag, addr, _, _ in segments),
            'K1 OpenSBI has no code at its entry point')
    return segments


def check_k3(image, enabled):
    require(settings.inspect(image) == dict(emulation=enabled, pxe=False, http=False), 'platform defaults mismatch')


def check_unmatched(rom, enabled):
    _, areas = settings.read_layout(rom)
    cbfs, boot = areas['COREBOOT'], areas['BOOTBLOCK']
    require(areas['PLATFORM_CONFIG'].flags == settings.FMAP_PRESERVE, 'invalid platform settings flags')
    require(cbfs.offset + cbfs.size == len(rom), 'CBFS does not end at the image boundary')
    require(settings.inspect(rom) == dict(emulation=enabled, pxe=False, http=False), 'platform defaults mismatch')


LAYOUT_CHECKS = {'k3': check_k3, 'unmatched': check_unmatched}


def filename(value):
    if not value or Path(value).name != value or value in ('.', '..'):
        raise argparse.ArgumentTypeError('expected a filename without a directory')
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('build', type=Path)
    parser.add_argument('--fd', type=filename, required=True)
    parser.add_argument('--dtb', nargs=3, action='append', required=True,
                        metavar=('FILE', 'ENTRY', 'COMPATIBLE'))
    parser.add_argument('--images', nargs='+', type=filename, required=True)
    parser.add_argument('--rom', nargs=2, action='append', metavar=('IMAGE', 'VARIANT'), required=True)
    recovery = parser.add_mutually_exclusive_group(required=True)
    recovery.add_argument('--bootrom', type=filename)
    recovery.add_argument('--k1', nargs=3, type=Path, metavar=('LOADER', 'OPENSBI', 'RVA23'))
    recovery.add_argument('--bootblock', type=filename)
    recovery.add_argument('--usb-storage', action='store_true')
    recovery.add_argument('--uart', type=filename)
    parser.add_argument('--cbfstool', type=Path, required=True)
    parser.add_argument('--address', type=lambda s: int(s, 0), required=True)
    parser.add_argument('--fd-size', type=lambda s: int(s, 0), required=True)
    args = parser.parse_args()
    build = args.build.resolve()
    options = dict(line.split('=', 1) for line in (build / 'build-options.txt').read_text().splitlines())
    board = options['BOARD']
    require(board in set(LAYOUT_CHECKS) | set(settings.STAGE_LAYOUTS) | {'k1'}, 'unsupported firmware layout')
    require(options['EMULATION_ENABLE'] in ('TRUE', 'FALSE'), 'invalid emulation setting')
    names = set(args.images)
    require(len(names) == len(args.images), 'duplicate image filename')
    roms = dict(args.rom)
    require(len(roms) == len(args.rom), 'duplicate ROM filename')
    for name in roms:
        filename(name)
    variants = set(roms.values())
    if not args.k1:
        require(len(variants) == len(roms) and variants <= {'normal', 'recovery'} and
                'normal' in variants, 'invalid or duplicate ROM variant')
    if args.k1:
        from k1 import image as k1image
        require(board == 'k1' and roms == {'normal-boot0.bin': 'emmc', 'normal-spi.bin': 'spi',
                                           'recovery-sd.img': 'sd'}, 'unexpected K1 image roles')
        loader, native, compat = args.k1
        k1_payloads = {
            'fallback/opensbi': k1_sbi_segments(native, args.address),
            'fallback/opensbi-rva23': k1_sbi_segments(compat, args.address),
        }
        require(k1_payloads['fallback/opensbi'] != k1_payloads['fallback/opensbi-rva23'],
                'K1 native and RVA23U64 payloads are identical')
    if args.bootrom:
        require(board == 'k3' and variants == {'normal'}, 'unexpected BootROM recovery inputs')
    if args.bootblock:
        require(board == 'unmatched' and variants == {'normal', 'recovery'}, 'unexpected JTAG recovery inputs')
    if args.uart:
        require(board == 'p550' and variants == {'normal', 'recovery'}, 'unexpected UART recovery inputs')
    if args.usb_storage:
        require(board in ('megrez', 'starpro64') and variants == {'normal'}, 'unexpected USB recovery inputs')
    recovery_file = args.bootrom or args.bootblock or args.uart
    dtb_files = {filename(name) for name, _, _ in args.dtb}
    device_trees = {entry: model for _, entry, model in args.dtb}
    require(len(dtb_files) == len(args.dtb), 'duplicate DTB filename')
    require(len(device_trees) == len(args.dtb), 'duplicate DTB entry')
    require(args.fd not in dtb_files and recovery_file not in roms and
            not ((dtb_files | {args.fd}) & (set(roms) | {recovery_file})), 'conflicting image roles')
    recovery_names = {recovery_file} if recovery_file else set()
    require(set(roms) | recovery_names <= names, 'missing ROM or recovery image')
    require(names <= set(roms) | {recovery_file, args.fd} | dtb_files, 'image has no validation rule')
    checksums = {}
    for line in (build / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split()
        require(name in names and name not in checksums, 'unexpected checksum entry')
        checksums[name] = digest
    require(set(checksums) == names, 'missing checksum entry')
    images = {name: (build / name).read_bytes() for name in names}
    for name, data in images.items():
        require(hashlib.sha256(data).hexdigest() == checksums[name], name + ': checksum mismatch')
    fd = (build / args.fd).read_bytes()
    check_fd(fd, args.fd_size)
    for name, entry, board_compatible in args.dtb:
        path = build / name
        dtb = path.read_bytes()
        require(len(dtb) >= DTB_HEADER.size, f'{entry}: truncated DTB header')
        magic, size, *_ = DTB_HEADER.unpack_from(dtb)
        require(magic == DTB_MAGIC and size == len(dtb), f'{entry}: invalid DTB header')
        compatible = subprocess.check_output(['fdtget', '-t', 's', str(path), '/', 'compatible'], text=True).split()
        if board == 'k1':
            require(entry == name and 'spacemit,k1' in compatible,
                    f'{entry}: invalid K1 device tree name or SoC')
        if board in ('k1', 'k3'):
            require(compatible[:1] == [board_compatible], f'{entry}: incorrect first compatible')
        else:
            require(board_compatible in compatible, f'{entry}: device tree board mismatch')
    enabled = options['EMULATION_ENABLE'] == 'TRUE'
    p550_roms = {}
    uart_stages = eic7700image.check_uart(images[args.uart], settings.STAGE_LAYOUTS['p550']) if args.uart else None
    for name, variant in roms.items():
        rom = images[name]
        if args.k1:
            k1image.verify(variant, rom, (build / 'normal.rom').read_bytes(),
                           loader.read_bytes())
        elif board in settings.STAGE_LAYOUTS:
            layout = settings.STAGE_LAYOUTS[board]
            if variant == 'normal':
                require(len(rom) == layout.image_bytes, 'invalid EIC7700 SPI size')
                stages = eic7700image.entries(rom, firmware_bytes=layout.firmware_bytes,
                    stage_addresses=(layout.scpu_address, layout.scpu_address, layout.mcpu_address))
                require(settings.check_layout(rom) == board, 'embedded board differs')
                require(settings.inspect(rom) == dict(emulation=enabled, pxe=False, http=False), 'platform defaults mismatch')
                tail = bytearray(rom[layout.firmware_bytes:])
                defaults, stride = settings.DEFAULT_LAYOUTS[board]
                for slot in range(settings.SLOT_COUNT):
                    start = defaults + slot * stride - layout.firmware_bytes
                    tail[start:start + stride] = b'\xff' * stride
                require(tail == b'\xff' * len(tail), 'packaged EIC7700 persistent stores must be erased')
                for index in range(2):
                    offset, size, *_ = stages[index]
                    start = offset + eic7700image.SIGNATURE_BYTES
                    payload = rom[start:start + size]
                    if index == 0:
                        require(payload == (build / 'sys-init.bin').read_bytes() and
                                (uart_stages is None or payload == uart_stages[index]),
                                'SPI and UART system initialization differ')
                    else:
                        eic7700image.check_ddr(payload)
                        require(payload == (build / 'ddr.bin').read_bytes(),
                                'SPI DDR payload differs from source')
                        if uart_stages is None:
                            continue
                        eic7700image.check_ddr(uart_stages[index], recovery=True)
                        require(uart_stages[index] == (build / 'ddr-recovery.bin').read_bytes(),
                                'UART DDR payload differs from source')
                        require(payload[4:] == uart_stages[index][4:],
                                'SPI and UART DDR programs differ beyond their entry jump')
                offset, size, *_ = stages[2]
                start = offset + eic7700image.SIGNATURE_BYTES
                rom = rom[start:start + size]
            require(len(rom) == layout.coreboot_bytes, 'invalid EIC7700 RAM firmware size')
            p550_roms[variant] = rom
        else:
            detected_board, areas = settings.read_layout(rom)
            require(detected_board == board, 'ROM layout differs from the build board')
            LAYOUT_CHECKS[board](rom, enabled)
        if args.bootrom:
            require(k3image.bootrom_payload(build / name) == images[args.bootrom],
                    'BootROM recovery entry differs from the SPI image')
        if args.bootblock and variant == 'recovery':
            bootblock = images[args.bootblock]
            start = jump_target(rom)
            require(0 < len(bootblock) <= areas['BOOTBLOCK'].size - start,
                    'recovery bootblock exceeds its reservation')
            require(rom[start:start + len(bootblock)] == bootblock, 'recovery bootblock differs')
        tool = str(args.cbfstool.resolve())
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            (temp / 'rom').write_bytes(rom)
            for dtb_file, entry, _ in args.dtb:
                subprocess.run([tool, str(temp / 'rom'), 'extract', '-n', entry, '-f', str(temp / 'dtb')], check=True)
                require((temp / 'dtb').read_bytes() == (build / dtb_file).read_bytes(),
                        f'{entry}: embedded device tree differs')

            check_payload(extract_payload(tool, temp, 'fallback/payload'),
                          [(b'CODE', args.address, fd, len(fd))], args.address)
            if args.k1:
                for entry, segments in k1_payloads.items():
                    check_payload(extract_payload(tool, temp, entry), segments, 0)
    if args.uart:
        require(p550_roms['normal'] == p550_roms['recovery'], 'SPI and JTAG firmware differ')
    result = {'board': board}
    if len(device_trees) == 1:
        result['compatible'] = next(iter(device_trees.values()))
    else:
        result['device_trees'] = device_trees
    result['images'] = {name: {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                        for name, data in sorted(images.items())}
    (build / 'image-checks.json').write_text(json.dumps(result, indent=2) + '\n')
    print(board + ': containers, payloads and checksums verified')


if __name__ == '__main__':
    main()
