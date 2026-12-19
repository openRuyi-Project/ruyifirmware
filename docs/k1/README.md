# SpacemiT K1

The K1 image supports the Banana Pi BPI-F3 with dual-rank LPDDR4X.
Boot from eMMC boot0 or a recovery microSD card. Each image includes
the SRAM loader, coreboot, OpenSBI, EDK2 and the board device tree.

Coreboot selects the device tree by the product name in the board
EEPROM. It uses the BPI-F3 device tree if the EEPROM is unreadable or
invalid. If a valid EEPROM identifies an unsupported board, boot stops.

See [Installation](INSTALL.txt) for media selection and write instructions.

## Boot

Use a serial terminal at 115200 baud, 8N1, with no flow control. Set the
terminal to 80 columns and 25 rows. Press F2 for Setup or F12 for the
boot menu. Select **Firmware Setup** to open Setup from the boot menu.

For automatic boot, place the RISC-V EFI loader at
`\EFI\BOOT\BOOTRISCV64.EFI` on a FAT system partition. Use the eMMC
user area, an SD card, a USB drive or an NVMe drive. Connect removable
media before power-on.

PXE and HTTP Boot are disabled by default. Enable the required option
in [Platform Settings](#platform-settings). Configure the boot server
to provide a RISC-V EFI image.
Configure DHCP to advertise the filename or HTTP URL. HTTP Boot supports
plain HTTP only. Connect an onboard Ethernet port before power-on.
Press F12 to view the available boot entries. The firmware reads the
Ethernet addresses from the board EEPROM.

UEFI uses the serial console. The virtual clock starts at the firmware
build time. On the BPI-F3, UEFI variables are available only during
boot. Linux cannot use `efibootmgr` to change the boot order.

## Platform Settings

K1 saves platform settings across restarts. The BPI-F3 stores them
in eMMC boot0. Boot from that partition to edit the settings on this
board. SD recovery shows read-only build defaults.

Press F2 and open **Platform Settings**. Press F10 to save changes.
Restart to apply them.

| RVA23U64 emulation | Behavior |
| --- | --- |
| Disabled (default) | Use the native instruction set. |
| Instructions only | Emulate missing instructions without changing the ISA reported to Linux. |
| Instructions and Linux device tree | Also report the emulated extensions to Linux. |

The K1 payload emulates Zimop, Zcmop, Zcb, Zfa, Zvbb and Zawrs.
Neither mode provides Supm for user-mode pointer masking.

## Build

Run these commands from the repository root.

```sh
sudo bash ci/install-deps.sh
make BOARD=k1 prepare
make BOARD=k1 TARGET=RELEASE package
```

Use `TARGET=DEBUG` for additional serial output. The packages are in
`dist/k1/RELEASE/` and `dist/k1/DEBUG/`.

The build extracts a precompiled LPDDR4X training program from a
[pinned SpacemiT source file](https://github.com/spacemit-com/uboot-2022.10/blob/7373eca5113a25b1b301f03b11f10839d80116bb/drivers/ddr/spacemit/k1x/ddr_init_asic.h)
and checks its size and SHA-256 digest. Set `K1_TRAINING_SOURCE` to a
local copy of that file to skip the download.

Each build uses temporary development keys for the K1 BootROM signatures.
Image checksums change between builds. Use these images only on boards
that accept development keys.
