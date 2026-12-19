# SPDX-License-Identifier: MIT
"""Check CBFS load records for flat firmware and multi-segment payloads."""
import importlib.util
import lzma
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    'verify_images', Path(__file__).resolve().parents[1] / 'verify-images.py')
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)
segment = verify.PAYLOAD_SEGMENT


def compress(data):
    raw = lzma.compress(data, format=lzma.FORMAT_ALONE)
    return raw[:5] + len(data).to_bytes(8, 'little') + raw[13:]


class PayloadTests(unittest.TestCase):
    def test_flat_binary(self):
        data = b'firmware'
        header = segment.pack(b'CODE', 0, 2 * segment.size, 4096, len(data), len(data))
        entry = segment.pack(b'ENTR', 0, 0, 4096, 0, 0)
        expected = [(b'CODE', 4096, data, len(data))]
        verify.check_payload(header + entry + data, expected, 4096)
        for invalid in (header, header + entry + data + b'!', header + entry + data[::-1]):
            with self.assertRaises(ValueError):
                verify.check_payload(invalid, expected, 4096)

    def test_elf_segments(self):
        code = b'code' * 128
        packed = compress(code)
        first = 4 * segment.size
        second = first + len(packed)
        image = (segment.pack(b'CODE', 1, first, 0, len(packed), len(code))
                 + segment.pack(b'DATA', 0, second, 4096, 3, 8)
                 + segment.pack(b'BSS ', 0, second + 3, 8192, 0, 16)
                 + segment.pack(b'ENTR', 0, 0, 0, 0, 0) + packed + b'abc')
        expected = [(b'CODE', 0, code, len(code)), (b'DATA', 4096, b'abc', 8),
                    (b'BSS ', 8192, b'', 16)]
        verify.check_payload(image, expected, 0)
        for offset in (0, segment.size + 11, 2 * segment.size + 23, 3 * segment.size + 19):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                changed = bytearray(image)
                changed[offset] ^= 1
                verify.check_payload(changed, expected, 0)

    def test_compression_format(self):
        data = b'abc' * 128
        packed = compress(data)
        for name, invalid in [('XZ', lzma.compress(data)), ('short', packed[:12]),
                              ('truncated', packed[:-4]), ('trailing', packed + b'!'),
                              ('concatenated', packed + compress(b''))]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify.decompress_segment(invalid, len(data))


if __name__ == '__main__':
    unittest.main()
