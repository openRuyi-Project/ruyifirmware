# SpacemiT K1

The Banana Pi BPI-F3 and Orange Pi RV2 use the same K1 firmware.
Choose the image for the boot medium. All three images contain the
same coreboot ROM, both device trees, OpenSBI and EDK2.

| Board | Normal boot | Recovery |
| --- | --- | --- |
| Banana Pi BPI-F3 | `normal-boot0.bin` in eMMC boot0 | `recovery-sd.img` |
| Orange Pi RV2 | `normal-spi.bin` in SPI NOR | `recovery-sd.img` |

Coreboot selects the device tree from the product name in the board
EEPROM. The RV2 names `x1_orangepi-rv2`, `k1-x_InnoBoard-Pi` and
`k1-orangepi-rv2` all select `k1-orangepi-rv2.dtb`. A valid record
without a product name selects the BPI-F3 and retains valid Ethernet
addresses. An unreadable or invalid EEPROM also selects the BPI-F3,
without EEPROM addresses. An unknown product name stops the boot.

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

In the UEFI Shell, run `tlv_eeprom -r` to read the board EEPROM. This
discards staged changes. Run `help tlv_eeprom` for the other options.

On the RV2, SPI boot provides persistent UEFI variables. Linux can
use `efibootmgr` to change the boot order. UEFI reserves the flash
controller for runtime access. Boot the SD recovery image to update
the SPI firmware from Linux. If the initial SPI NOR probe fails,
UEFI uses temporary variables and cannot save Platform Settings.

On the BPI-F3 and during SD recovery, UEFI variables are available
only during boot. The virtual clock starts at the firmware build time.

## Platform Settings

Boot from eMMC boot0 on the BPI-F3 or SPI NOR on the RV2 to save
settings across restarts. SD recovery shows read-only build defaults.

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
