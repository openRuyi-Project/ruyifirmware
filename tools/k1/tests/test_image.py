#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the initial settings area in K1 release images."""
import importlib.util
from pathlib import Path
import struct
import unittest
import zlib

spec = importlib.util.spec_from_file_location(
    'k1_image', Path(__file__).resolve().parents[1] / 'image.py')
image = importlib.util.module_from_spec(spec)
spec.loader.exec_module(image)


class ImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rom = bytearray(image.ROM_SIZE)
        image.FMAP_HEADER.pack_into(rom, image.FMAP, b'__FMAP__', 1, 1, 0,
                                    len(rom), b'FLASH', len(image.LAYOUT))
        pos = image.FMAP + image.FMAP_HEADER.size
        for name, (offset, size) in image.LAYOUT.items():
            image.FMAP_AREA.pack_into(rom, pos, offset, size, name, 0)
            pos += image.FMAP_AREA.size
        rom[image.BOOTBLOCK:image.BOOTBLOCK + 4] = b'BOOT'
        rom[image.CBFS:image.CBFS + 8] = b'LARCHIVE'
        cls.rom = bytes(rom)
        cls.sram = image.PLACEHOLDER
        cls.emmc = image.pack('emmc', cls.rom, cls.sram)
        cls.sd = image.pack('sd', cls.rom, cls.sram)
        cls.spi = image.pack('spi', cls.rom, cls.sram)

    def test_release_images(self):
        self.assertEqual(self.emmc[0x5d000:0x60000], b'K1CFG001' + bytes(0x3000 - 8))
        self.assertEqual(self.sd[0x5d000:0x60000], bytes(0x3000))
        for media, data in (('emmc', self.emmc), ('sd', self.sd), ('spi', self.spi)):
            with self.subTest(media=media):
                image.verify(media, data)
                image.verify(media, data, self.rom, self.sram)

    def test_spi_bootinfo(self):
        fields = image.INFO.unpack_from(self.spi)
        self.assertEqual(fields, (0xb00714f0, 0x10001, b'NORF', 256, 0x10000,
                                  0x100000, 0x20000, 0, 0x36000))
        self.assertEqual(image.INFO_CRC.unpack_from(self.spi, image.INFO.size)[0],
                         zlib.crc32(self.spi[:image.INFO.size]))
        self.assertEqual(self.spi[0x5d000:0x60000], bytes(0x3000))
        self.assertEqual(self.spi[image.BOOTBLOCK:], self.sd[image.BOOTBLOCK:])
        self.assertEqual(self.spi[image.BOOTBLOCK:], self.emmc[image.BOOTBLOCK:])
        for media in ('sd', 'emmc'):
            with self.assertRaises(ValueError):
                image.verify(media, self.spi)
        mixed = self.spi[:0x20000] + self.sd[0x20000:]
        with self.assertRaises(ValueError):
            image.verify('spi', mixed)

    def test_marker_and_padding_required(self):
        for offset in (0x5cfff, 0x5d000, 0x5d007, 0x5d008, 0x5dfff,
                       0x5e1ff, 0x5e200, 0x5f1ff, 0x5f200, 0x5ffff):
            with self.subTest(offset=hex(offset)):
                changed = bytearray(self.emmc)
                changed[offset] ^= 1
                with self.assertRaises(ValueError):
                    image.verify('emmc', bytes(changed))

    def test_sd_rejects_emmc_marker(self):
        changed = bytearray(self.sd)
        changed[0x5d000:0x5d008] = b'K1CFG001'
        with self.assertRaises(ValueError):
            image.verify('sd', bytes(changed))

    def test_release_rejects_saved_settings(self):
        fields = struct.pack('<8sIII', b'K1SET001', 1, 7, 2)
        slot = (fields + struct.pack('<I', zlib.crc32(fields))).ljust(512, b'\0')
        for offset in (0x5e000, 0x5f000):
            with self.subTest(offset=hex(offset)):
                changed = bytearray(self.emmc)
                changed[offset:offset + 512] = slot
                with self.assertRaises(ValueError):
                    image.verify('emmc', bytes(changed))


if __name__ == '__main__':
    unittest.main()
