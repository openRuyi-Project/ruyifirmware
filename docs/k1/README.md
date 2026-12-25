# SpacemiT K1 (Banana Pi BPI-F3 and Orange Pi RV2)

The **Banana Pi BPI-F3** and **Orange Pi RV2** share one K1 firmware package.
All three images in the archive contain the same coreboot ROM, both board
device trees, OpenSBI, and EDK2. They differ only in the BootROM header for the
target boot medium.

| Board | Normal boot image | Recovery image |
| --- | --- | --- |
| Banana Pi BPI-F3 | `normal-boot0.bin` (`eMMC boot0`) | `recovery-sd.img` (microSD card) |
| Orange Pi RV2 | `normal-spi.bin` (SPI NOR) | `recovery-sd.img` (microSD card) |

See [INSTALL.txt](INSTALL.txt) for media preparation and flashing steps.

## Board detection and EEPROM

At startup, coreboot reads the product name from the onboard TLV EEPROM to
select the board device tree.

| EEPROM state | Firmware behavior |
| --- | --- |
| Product `x1_orangepi-rv2`, `k1-x_InnoBoard-Pi`, or `k1-orangepi-rv2` | Selects `k1-orangepi-rv2.dtb` |
| Valid record with no product name | Selects BPI-F3 DTB and keeps valid EEPROM MAC addresses |
| Unreadable or invalid EEPROM | Selects BPI-F3 DTB without EEPROM MAC addresses |
| Unknown product name | Stops boot |

In the UEFI Shell, run `tlv_eeprom -r` to inspect the board EEPROM and discard
any staged edits. Run `help tlv_eeprom` to list all options.

## Booting and Firmware Setup

Connect a serial terminal at **115200 baud, 8N1, no flow control**, sized to
**80 by 25** characters. During the boot countdown, press **F2** for **Firmware
Setup**, **F9** for **USB Fastboot**, or **F12** for **Boot Manager** (which
also includes entries for Firmware Setup and USB Fastboot).

For automatic OS boot, place your RISC-V UEFI loader at
`\EFI\BOOT\BOOTRISCV64.EFI` on a FAT EFI System Partition in the eMMC user area
or on a microSD card, USB drive, or NVMe drive. Connect removable media before
powering on the board.

### Network boot

PXE and HTTP Boot are disabled by default. Enable the desired option under
**Platform Settings** in Setup, save, and reboot. Configure your DHCP and boot
servers to supply a RISC-V EFI image (HTTP Boot supports plain `http://` URLs
only). Connect an onboard Ethernet port before power-on and press **F12** to
choose the network boot entry. Firmware reads Ethernet MAC addresses from the
board EEPROM.

### UEFI variables and settings persistence

| Boot source | Runtime UEFI variables | Platform Settings |
| --- | --- | --- |
| Orange Pi RV2 (SPI NOR) | Persistent in SPI NOR (`efibootmgr` works in Linux) | Persistent in SPI NOR |
| Banana Pi BPI-F3 (`eMMC boot0`) | Volatile (boot time only) | Persistent in `eMMC boot0` |
| microSD recovery (either board) | Volatile (boot time only) | Read-only build defaults |

On the Orange Pi RV2, SPI boot reserves the flash controller for UEFI runtime
access, so boot from the microSD recovery card whenever you want to update SPI
NOR from Linux. If the initial SPI NOR probe fails at startup, UEFI falls back
to volatile RAM variables and makes Platform Settings read-only. On the BPI-F3
and during microSD recovery, the virtual RTC starts from the firmware build
time.

## Firmware Update

Copy the image and its matching `SHA256SUMS` to the same directory on a FAT
volume. Use `normal-boot0.bin` for the BPI-F3 or `normal-spi.bin` for the RV2.
Connect the drive, press **F2** during the boot countdown and open
**Firmware Update**. Check the board and target before confirming. See the
[installation guide](INSTALL.txt) for recovery and restart instructions.

## USB Fastboot

Press **F9** during the boot countdown (or choose **USB Fastboot** in **Boot
Manager**) and connect to the board's BootROM download port. See
[INSTALL.txt](INSTALL.txt) for cabling and flashing commands.

| Fastboot target | Storage medium |
| --- | --- |
| `firmware` | Validated firmware update (BPI-F3 `eMMC boot0` or RV2 SPI NOR) |
| `mmc0` | eMMC user area |
| `mmc0boot0`, `mmc0boot1` | eMMC hardware boot partitions |
| `mmc1` | microSD card |
| `nvme0n1` | Namespace 1 on the first NVMe controller |
| `spi0` or `spi` | Full 16 MiB SPI NOR chip (Orange Pi RV2) |

Fastboot prints detected storage targets and their capacities on the serial
console. Fastboot omits USB drives so they remain available as UEFI boot media.

Use the `firmware` target for routine updates. Like Setup, it preserves
BPI-F3 settings when the Ruyi `boot0` layout marker is intact. On the RV2,
it preserves both Platform Settings and UEFI variables. A raw `spi0` or `spi`
write replaces the entire 16 MiB chip and erases space after the 4 MiB image. A
raw `mmc0boot0` write skips board validation and can overwrite BPI-F3 settings.

## Platform Settings

Boot from `eMMC boot0` (BPI-F3) or SPI NOR (Orange Pi RV2) to save settings
across reboots. Press **F2**, open **Platform Settings**, and press **F10** to
save and reboot. MicroSD recovery ignores saved settings and uses
`Instructions only`.

| RVA23U64 emulation | Behavior |
| --- | --- |
| `Disabled` | Use only the native K1 instruction set. |
| `Instructions only` (default) | Emulate missing instructions without changing the ISA list in the Linux device tree. |
| `Instructions and Linux device tree` | Enable emulation and report the emulated extensions to Linux. |

The K1 trap handler emulates `Zimop`, `Zcmop`, `Zcb`, `Zfa`, `Zvbb`, and
`Zawrs`. Neither mode provides user-mode pointer masking (`Supm`).

## Building from source

Run these commands from the repository root:

```sh
sudo bash ci/install-deps.sh
make BOARD=k1 prepare
make BOARD=k1 TARGET=RELEASE package
```

Set `TARGET=DEBUG` for verbose serial diagnostics. Output packages are written
to `dist/k1/RELEASE/` and `dist/k1/DEBUG/`.

During `prepare`, the build extracts a precompiled LPDDR4X training binary from
a [pinned SpacemiT U-Boot header](https://github.com/spacemit-com/uboot-2022.10/blob/7373eca5113a25b1b301f03b11f10839d80116bb/drivers/ddr/spacemit/k1x/ddr_init_asic.h)
and verifies its size and SHA-256 digest. For offline builds, set
`K1_TRAINING_SOURCE` to a local copy of `ddr_init_asic.h`.

> **Note:** Each build signs the BootROM headers with temporary development
> keys, so image checksums change between builds. Flash these images only on
> boards that accept development signing keys.
