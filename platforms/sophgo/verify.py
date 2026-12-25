#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify SOPHGO SD boot files and CBFS payloads against their build inputs."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import struct
import subprocess
import tempfile

from elftools.elf.elffile import ELFFile


def require(valid, message):
    if not valid:
        raise ValueError(message)


def check_self(data, segments, entry):
    header = struct.Struct('>4sIIQII')
    for index, (kind, addr, content, memsz) in enumerate(segments):
        tag, compression, start, load, size, memory = header.unpack_from(data, index * header.size)
        require((tag, load, memory) == (kind, addr, memsz), 'CBFS segment layout differs')
        require(start >= header.size * (len(segments) + 1) and start + size <= len(data),
                'CBFS segment outside payload')
        block = data[start:start + size]
        require(compression in (0, 1), 'unsupported CBFS compression')
        require((lzma.decompress(block) if compression else block) == content,
                'CBFS segment differs from its input')
    require(header.unpack_from(data, len(segments) * header.size) == (b'ENTR', 0, 0, entry, 0, 0),
            'incorrect entry point')


def check_sg2042_sbi_entry(elf, start, limit):
    require(start == 0 and elf.header.e_entry == start, 'SG2042 OpenSBI must start at zero')
    symbols = elf.get_section_by_name('.symtab')
    require(symbols is not None, 'missing OpenSBI symbols')
    for name in ('_fw_start', '_thead_tlb_flush_fixup_trap_handler', '_trap_handler'):
        entries = symbols.get_symbol_by_name(name)
        require(entries and len(entries) == 1, f'missing or ambiguous OpenSBI symbol {name}')
        address = entries[0]['st_value']
        if name == '_fw_start':
            require(address == start, 'OpenSBI firmware base differs from its entry point')
        require(start <= address < start + 0x1000, f'{name} is outside the first page')
        require(any(seg['p_type'] == 'PT_LOAD' and seg['p_flags'] & 1 and
                    seg['p_paddr'] <= address < seg['p_paddr'] + seg['p_filesz']
                    for seg in elf.iter_segments()), f'{name} is outside executable code')
    for seg in elf.iter_segments():
        if seg['p_type'] == 'PT_LOAD':
            require(seg['p_paddr'] + seg['p_memsz'] <= limit, 'OpenSBI exceeds its reservation')


def check_sbi_region(elf, start, limit, payload, payload_size, harts):
    size = limit - start
    require(size > 0 and size & (size - 1) == 0 and start % size == 0,
            'OpenSBI reservation must fit an aligned PMP region')
    require(limit <= payload or payload + payload_size <= start,
            'OpenSBI reservation overlaps the UEFI payload')

    symbols = elf.get_section_by_name('.symtab')
    fw_end = symbols.get_symbol_by_name('_fw_end')[0]['st_value']
    platform = symbols.get_symbol_by_name('platform')[0]['st_value']
    # Before generic platform init, hart_count holds SBI_HARTMASK_MAX_BITS.
    # Read hart_count, hart_stack_size and the empty heap from struct sbi_platform.
    offset, = elf.address_offsets(platform + 0x50, 12)
    elf.stream.seek(offset)
    mask_bits, stack_size, heap_base = struct.unpack('<III', elf.stream.read(12))
    require(mask_bits >= harts and stack_size > 0, 'invalid OpenSBI hart configuration')
    # Mirror fw_platform_calculate_heap_size() for the RV64 generic platform.
    # Each TLB request has 24 bytes of fields followed by an RV64 hart mask.
    request_size = 24 + 8 * ((mask_bits + 63) // 64)
    heap = heap_base + 4096 * harts + request_size * harts * harts
    runtime_end = fw_end + harts * stack_size + ((heap + 1023) & ~1023)
    require(start < fw_end and runtime_end <= limit,
            f'OpenSBI runtime ends at {runtime_end:#x}, outside {start:#x}..{limit:#x}')


def check_cbfs(build, rom, fd, sbi, boards, soc, payload_address, sbi_address, sbi_limit, explicit_board, variant):
    tool = build / 'coreboot-normal/cbfstool'
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'entry'
        def extract(name):
            subprocess.run([tool, rom, 'extract', '-U', '-n', name, '-f', path], check=True)
            return path.read_bytes()
        stage = extract('fallback/ramstage')
        original = build / f'coreboot-{variant}/coreboot.rom'
        subprocess.run([tool, original, 'extract', '-U', '-n', 'fallback/ramstage', '-f', path], check=True)
        require(stage == path.read_bytes(), f'wrong {variant} ramstage')
        for name, compatible in boards.items():
            name += '.dtb'
            require(extract(name) == (build / name).read_bytes(), f'{name} differs from Linux DTB')
            actual = subprocess.check_output(['fdtget', path, '/', 'compatible'], text=True).split()
            expected = [compatible, 'sophgo,' + soc]
            if compatible == 'sophgo,sg2042-pisces':
                expected.insert(1, 'sophgo,sg2042-dual')
            require(actual == expected, f'{name} has wrong board compatible')
        if soc == 'sg2042':
            listing = subprocess.check_output([tool, rom, 'print'], text=True)
            names = {name for name in (line.split()[0] for line in listing.splitlines() if line.strip())
                     if name.endswith('.dtb')}
            expected_dtbs = {name + '.dtb' for name in boards}
            if explicit_board:
                expected_dtbs.add('board.dtb')
                require(extract('board.dtb') == (build / 'sg2042-sophgo-pisces.dtb').read_bytes(),
                        'SPI board.dtb differs from the Pisces DTB')
            require(names == expected_dtbs, 'unexpected SG2042 SPI device trees')
        check_self(extract('fallback/payload'), [(b'CODE', payload_address, fd, len(fd))], payload_address)
        def check_opensbi(name, path):
            with path.open('rb') as src:
                elf = ELFFile(src)
                require(elf.header.e_entry == sbi_address, 'wrong OpenSBI link address')
                if soc == 'sg2042':
                    check_sg2042_sbi_entry(elf, sbi_address, sbi_limit)
                check_sbi_region(elf, sbi_address, sbi_limit, payload_address, len(fd),
                                 128 if explicit_board else 64)
                segments = [(b'CODE' if s['p_flags'] & 1 else b'DATA',
                             s['p_paddr'], s.data(), s['p_memsz'])
                            for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
                check_self(extract(name), segments, elf.header.e_entry)
        check_opensbi('fallback/opensbi', sbi)
        if soc == 'sg2044':
            compat = build / 'opensbi-rva23/platform/generic/firmware/fw_dynamic.elf'
            check_opensbi('fallback/opensbi-rva23', compat)
            require(compat.read_bytes() != sbi.read_bytes(), 'identical native and compatibility OpenSBI inputs')



def check_spi(build, table_offset, entries):
    spi = (build / 'normal-spi.bin').read_bytes()
    require(len(spi) == entries[-1][1] + len(entries[-1][3]), 'unexpected SPI image size')
    pos = table_offset
    for name, offset, lma, content in entries:
        magic, rawname, start, size, address = struct.unpack_from('<I32sII4xQ', spi, pos)
        require((magic, rawname.rstrip(b'\0'), start, size, address) ==
                (0x55aa55aa, name, offset, len(content), lma), 'wrong SPI descriptor')
        require(spi[start:start + size] == content, 'wrong SPI partition contents')
        pos += 56
    require(spi[pos:pos + 4] == b'\xff' * 4, 'unexpected SPI partition')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('boot_firmware', type=Path)
    parser.add_argument('--board', choices=('sg2042', 'sg2044'), default='sg2042')
    parser.add_argument('--pisces', action='store_true', help='expect board.dtb in both Pisces SPI and SD images')
    parser.add_argument('sbi', type=Path)
    args = parser.parse_args()
    require(not args.pisces or args.board == 'sg2042', 'Pisces requires SG2042')
    build = args.build.resolve()
    for variant in ('normal', 'recovery'):
        config = (build / f'coreboot-{variant}.config').read_text().splitlines()
        require(('CONFIG_SOPHGO_SD_RECOVERY=y' in config) == (variant == 'recovery'),
                f'incorrect {variant} variable policy')
    stages = build / 'coreboot-normal/cbfs/fallback'
    boot = (stages / 'bootblock.raw.bin').read_bytes()
    boot_address = 0x40000000 if args.board == 'sg2042' else 0x90000000
    with (stages / 'bootblock.debug').open('rb') as stream:
        boot_elf = ELFFile(stream)
        require(boot_elf.header.e_entry == boot_address, 'wrong SD bootblock entry')
        symbols = boot_elf.get_section_by_name('.symtab')
        sbi_address, sbi_limit = (symbols.get_symbol_by_name(name)[0]['st_value']
                                  for name in ('_opensbi', '_eopensbi'))
    rom = (build / 'zsbl.bin').read_bytes()
    fd = (build / (args.board.upper() + '.fd')).read_bytes()
    firmware = args.boot_firmware.read_bytes()
    require(len(rom) == 0x800000 and boot and rom.startswith(boot), 'wrong DRAM boot image')
    require(len(fd) == 0x800000 and fd[40:44] == b'_FVH' and
            struct.unpack_from('<Q', fd, 32)[0] == len(fd), 'wrong Ruyi code volume')
    if args.board == 'sg2042':
        if args.pisces:
            boards = {'sg2042-sophgo-pisces': 'sophgo,sg2042-pisces'}
        else:
            boards = {'sg2042-evb-v1': 'sophgo,sg2042-evb-v1',
                      'sg2042-milkv-pioneer': 'milkv,pioneer',
                      'sg2042-evb-v2': 'sophgo,sg2042-evb-v2'}
        payload_address = 0x02000000
        entries = [(b'fip.bin', 0x30000, 0, firmware),
                   (b'ruyi-vars', 0x700000, 0, b'\xff' * 0x90000),
                   (b'zsbl.bin', 0x800000, 0x40000000, rom)]
        check_spi(build, 0x600000, entries)
        directory = ''
    else:
        boards = {'sg2044-sophgo-srd3-10': 'sophgo,srd3-10',
                  'sg2044-sophgo-srd3-12': 'sophgo,srd3-12'}
        payload_address = 0x80200000
        directory = 'riscv64/'
        entries = [(b'fsbl.bin', 0x81000, 0x7010080000, firmware),
                   (b'ruyi-vars', 0xe00000, 0, b'\xff' * 0x90000),
                   (b'zsbl.bin', 0x1000000, 0x90000000, rom)]
        check_spi(build, 0x80000, entries)
    recovery = build / 'recovery-zsbl.bin'
    sd_boot = (build / 'coreboot-recovery/cbfs/fallback/bootblock.raw.bin').read_bytes()
    require(recovery.stat().st_size == len(rom) and recovery.read_bytes().startswith(sd_boot),
            'wrong SD bootblock')
    for path, variant in ((build / 'zsbl.bin', 'normal'), (recovery, 'recovery')):
        check_cbfs(build, path, fd, args.sbi, boards, args.board,
                   payload_address, sbi_address, sbi_limit, args.pisces, variant)
    require(rom != recovery.read_bytes(), 'SPI and SD boot images must differ')

    sd = build / 'recovery-sd.img'
    require(sd.stat().st_size == 64 * 1024 * 1024, 'unexpected SD image size')
    with sd.open('rb') as stream:
        mbr = stream.read(512)
        start, sectors = struct.unpack_from('<II', mbr, 454)
        require(mbr[450] == 0x0c and mbr[510:] == b'\x55\xaa' and start == 2048 and
                (start + sectors) * 512 == sd.stat().st_size, 'invalid SD partition')
        stream.seek(start * 512)
        boot_sector = stream.read(512)
    sector_bytes, cluster_sectors, reserved, fats = struct.unpack_from('<HBHB', boot_sector, 11)
    volume_sectors, fat_sectors = struct.unpack_from('<II', boot_sector, 32)
    data_sectors = sectors - reserved - fats * fat_sectors
    require(sector_bytes == 512 and volume_sectors == sectors and fat_sectors > 0 and
            cluster_sectors > 0 and data_sectors // cluster_sectors >= 65525,
            'SD partition does not meet the FAT32 cluster count requirement')
    files = {directory + args.boot_firmware.name: firmware, directory + 'zsbl.bin': recovery.read_bytes()}
    if args.board == 'sg2042':
        for name in boards:
            files[f'riscv64/{name}.dtb'] = (build / f'{name}.dtb').read_bytes()
        if args.pisces:
            files['riscv64/board.dtb'] = files['riscv64/sg2042-sophgo-pisces.dtb']
        entries = subprocess.check_output(['mdir', '-b', '-i', f'{sd}@@{512 * start}',
                                           '::/riscv64/'], text=True).splitlines()
        names = {line.lower().removeprefix('::/') for line in entries if line.lower().endswith('.dtb')}
        require(names == {name for name in files if name.endswith('.dtb')},
                'unexpected SG2042 SD device trees')
    for name, content in files.items():
        actual = subprocess.check_output(['mcopy', '-i', f'{sd}@@{512 * start}', '::/' + name, '-'])
        require(actual == content, f'SD {name} differs')
    images = {}
    for path in [build / 'normal-spi.bin', sd]:
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        images[path.name] = {'size': path.stat().st_size, 'sha256': digest}
    checks = {'board': args.board, 'images': images}
    if args.pisces:
        checks['pisces'] = {'sd_board_override': True, 'spi_board_override': True,
                            'dtb_sha256': hashlib.sha256(files['riscv64/sg2042-sophgo-pisces.dtb']).hexdigest()}
    (build / 'image-checks.json').write_text(json.dumps(checks, indent=2) + '\n')


if __name__ == '__main__':
    main()
