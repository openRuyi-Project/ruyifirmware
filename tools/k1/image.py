#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build or check a K1 SD, eMMC boot0 or SPI NOR image for non-secure boot only."""
import argparse
import hashlib
from pathlib import Path
import struct
import zlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ROM_SIZE = 0x400000
BOOTBLOCK = 0x60000
# eMMC boot0 reserves three 4 KiB pages for the marker and the two settings
# slots. A release image must have both slots and all padding cleared.
EMMC_SETTINGS_OFFSET = 0x5d000
EMMC_SETTINGS = b'K1CFG001'.ljust(BOOTBLOCK - EMMC_SETTINGS_OFFSET, b'\0')
FMAP = 0x80000
CBFS = 0x81000
FMAP_HEADER = struct.Struct('<8sBBQI32sH')
FMAP_AREA = struct.Struct('<II32sH')
LAYOUT = {
    b'BOOTROM': (0, BOOTBLOCK),
    b'BOOTBLOCK': (BOOTBLOCK, FMAP - BOOTBLOCK),
    b'FMAP': (FMAP, CBFS - FMAP),
    b'COREBOOT': (CBFS, ROM_SIZE - CBFS),
}

# BootROM fields follow board/spacemit/k1-x/configs/bootinfo_{sd,emmc}.json
# and fsbl.json in SpacemiT U-Boot. All media use a single FSBL.
MEDIA = {
    'sd': (b'SDC', 0x20000, 0),
    'emmc': (b'eMMC', 0x200, 1),
    'spi': (b'NORF', 0x20000, 2),
}
INFO = struct.Struct('<II4s4xIII4xIII20x')
INFO_CRC = struct.Struct('<I12x')
FSBL_LIMIT = 0x36000
# The SRAM loader ends before the DDR training area at 0xc0832000.
SRAM_LIMIT = 0xc0832000 - 0xc0801000
CONFIG_SIZE = 0x1000
CONFIG_OFFSET = 0x100
AIHD = struct.Struct('<4sBBHQQ8s')
ALIGN = 32
SIGNATURE_SIZE = 0x100
MAGIC = b'K1RUYI01'
RECORD = struct.Struct('<8sII')
PLACEHOLDER = RECORD.pack(MAGIC, 0x12345678, 0x5a5a5a5a)


def check_layout(rom):
    if len(rom) != ROM_SIZE:
        raise ValueError('Expected a 4 MiB K1 image')
    magic, major, minor, base, size, name, count = FMAP_HEADER.unpack_from(rom, FMAP)
    if (magic, major, minor, base, size, name.rstrip(b'\0')) != (b'__FMAP__', 1, 1, 0, ROM_SIZE, b'FLASH'):
        raise ValueError('Invalid K1 FMAP header')
    areas = {}
    if count > (CBFS - FMAP - FMAP_HEADER.size) // FMAP_AREA.size:
        raise ValueError('FMAP area table too long')
    for i in range(count):
        pos = FMAP + FMAP_HEADER.size + i * FMAP_AREA.size
        offset, length, name, _ = FMAP_AREA.unpack_from(rom, pos)
        name = name.rstrip(b'\0')
        if not name or name in areas or not length or offset + length > ROM_SIZE:
            raise ValueError('Invalid FMAP area')
        areas[name] = (offset, length)
    if any(areas.get(name) != area for name, area in LAYOUT.items()):
        raise ValueError('Unexpected K1 FMAP layout')
    if rom[CBFS:CBFS + 8] != b'LARCHIVE' or rom[BOOTBLOCK:BOOTBLOCK + 4] in (bytes(4), b'\xff' * 4):
        raise ValueError('Missing K1 bootblock or CBFS')


def bootinfo(media):
    flash_type, start, _ = MEDIA[media]
    page, total = (256, 0x100000) if media == 'spi' else (512, 0x10000000)
    body = INFO.pack(0xb00714f0, 0x10001, flash_type, page, 0x10000, total,
                     start, 0, FSBL_LIMIT)
    return body + INFO_CRC.pack(zlib.crc32(body))


def aihd(size):
    return AIHD.pack(b'AIHD', 1, 0, 0, size, 0, b'\xa5' * 8)


def public_bytes(key):
    return key.public_key().public_numbers().n.to_bytes(SIGNATURE_SIZE, 'big')


def certificate(root, loader):
    # BootROM uses a fixed four-slot key table. Only SPL is loaded here.
    table = struct.pack('<II', 0, 4)
    for i, name in enumerate((b'spl', b'uboot', b'kernel', b'rootfs')):
        table += struct.pack('<16sI', name, i)
    table += bytes(320) + hashlib.sha256(root).digest() + bytes(40)
    return aihd(CONFIG_SIZE) + table + loader + bytes(0x800 - len(loader))


def prefix(media, payload):
    # Sign the certificate and the SRAM loader separately.
    # Development keys live only for this invocation.
    root = rsa.generate_private_key(65537, 2048)
    loader = rsa.generate_private_key(65537, 2048)
    cert = certificate(public_bytes(root), public_bytes(loader))
    code = aihd(len(payload)) + payload
    block = public_bytes(root) + cert + root.sign(cert, padding.PKCS1v15(), hashes.SHA256())
    block = block.ljust(CONFIG_SIZE - AIHD.size, bytes(1))
    block += code + loader.sign(code, padding.PKCS1v15(), hashes.SHA256())
    header = bootinfo(media).ljust(MEDIA[media][1], bytes(1)) + block
    if media == 'emmc':
        return header.ljust(EMMC_SETTINGS_OFFSET, b'\0') + EMMC_SETTINGS
    return header.ljust(BOOTBLOCK, b'\0')


def verify_signatures(block, size):
    def check(modulus, data, signature):
        key = rsa.RSAPublicNumbers(65537, int.from_bytes(modulus, 'big')).public_key()
        if key.key_size != 2048:
            raise ValueError('Expected an RSA-2048 key')
        try:
            key.verify(signature, data, padding.PKCS1v15(), hashes.SHA256())
        except InvalidSignature as exc:
            raise ValueError('Invalid K1 BootROM signature') from exc

    root = block[:CONFIG_OFFSET]
    loader = block[0x300:0x400]
    cert = block[CONFIG_OFFSET:0xb00]
    end = CONFIG_SIZE + size
    if (cert != certificate(root, loader) or any(block[0xc00:CONFIG_SIZE - AIHD.size])
            or block[CONFIG_SIZE - AIHD.size:CONFIG_SIZE] != aihd(size)
            or any(block[end + SIGNATURE_SIZE:])):
        raise ValueError('Invalid K1 certificate, AIHD header or padding')
    check(root, cert, block[0xb00:0xc00])
    check(loader, block[CONFIG_SIZE - AIHD.size:end], block[end:end + SIGNATURE_SIZE])


def record(media, tail):
    return RECORD.pack(MAGIC, MEDIA[media][2], zlib.crc32(tail))


def check_size(size):
    if (not 0 < size <= SRAM_LIMIT or size % ALIGN
            or CONFIG_SIZE + size + SIGNATURE_SIZE > FSBL_LIMIT):
        raise ValueError('Invalid K1 SRAM payload size')


def prepare_loader(media, tail, sram):
    if sram.count(MAGIC) != 1 or PLACEHOLDER not in sram:
        raise ValueError('Expected one unpatched K1RUYI01 record in SRAM input')
    payload = sram.replace(PLACEHOLDER, record(media, tail))
    payload += bytes(-len(payload) % ALIGN)
    check_size(len(payload))
    return payload


def pack(media, rom, sram):
    check_layout(rom)
    if rom[:BOOTBLOCK].strip(b'\0\xff'):
        raise ValueError('Expected an empty BOOTROM region')
    tail = rom[BOOTBLOCK:]
    return prefix(media, prepare_loader(media, tail, sram)) + tail


def verify(media, image, rom=None, sram=None):
    """Check the BootROM format and CRC. Pass sram to compare all loader bytes."""
    check_layout(image)
    body = MEDIA[media][1] + CONFIG_SIZE
    size = AIHD.unpack_from(image, body - AIHD.size)[4]
    check_size(size)
    payload = image[body:body + size]
    start = MEDIA[media][1]
    if image[:start] != bootinfo(media).ljust(start, bytes(1)):
        raise ValueError('Invalid K1 boot information')
    end = BOOTBLOCK
    if media == 'emmc':
        end = EMMC_SETTINGS_OFFSET
        if image[end:BOOTBLOCK] != EMMC_SETTINGS:
            raise ValueError('Invalid K1 eMMC settings marker or nonempty release settings')
    verify_signatures(image[start:end], size)
    tail = image[BOOTBLOCK:]
    if payload.count(MAGIC) != 1 or record(media, tail) not in payload:
        raise ValueError('Invalid K1 medium or coreboot CRC32')
    if rom is not None and (len(rom) != ROM_SIZE or rom[BOOTBLOCK:] != tail):
        raise ValueError('Image does not match the input coreboot ROM')
    if sram is not None and prepare_loader(media, tail, sram) != payload:
        raise ValueError('Image does not match the input SRAM binary')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('pack', 'verify'):
        cmd = commands.add_parser(action)
        cmd.add_argument('--media', choices=MEDIA, required=True)
        cmd.add_argument('--rom', type=Path, required=action == 'pack',
                         help='CBFS-populated 4 MiB coreboot ROM')
        cmd.add_argument('--sram', type=Path, required=action == 'pack',
                         help='Original loader binary, needed to check all SRAM bytes')
        if action == 'pack':
            cmd.add_argument('--output', type=Path, required=True)
        else:
            cmd.add_argument('--image', type=Path, required=True)
    args = parser.parse_args()
    try:
        for path in (args.rom, args.sram, getattr(args, 'image', None)):
            if path and not path.is_file():
                raise ValueError(f'Expected a regular input file at {path}')
        rom = args.rom.read_bytes() if args.rom else None
        sram = args.sram.read_bytes() if args.sram else None
        if args.action == 'pack':
            path = args.output
            if path.is_symlink() or (path.exists() and not path.is_file()):
                raise ValueError('Output must be a regular file')
            if path.exists() and (path.samefile(args.rom) or path.samefile(args.sram)):
                raise ValueError('Input and output paths must differ')
            image = pack(args.media, rom, sram)
            verify(args.media, image, rom, sram)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(image)
        else:
            path = args.image
            image = path.read_bytes()
            verify(args.media, image, rom, sram)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'{path}: {len(image)} bytes, SHA256 {hashlib.sha256(image).hexdigest()}')


if __name__ == '__main__':
    main()
