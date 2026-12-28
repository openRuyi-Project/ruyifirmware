# Platform Settings and Defaults

Press **F2** at boot (or select **Firmware Setup** in **Boot Manager** via
**F12**) to enter **Firmware Setup**. Open **Platform Settings**, adjust the
options for your board, save your changes, and reboot to apply them.

| Setting | Default | Availability and behavior |
| --- | --- | --- |
| UEFI driver emulation | Enabled | All boards built with `X64EMU_ENABLE=TRUE` |
| PXE Boot | Disabled | All boards |
| HTTP Boot | Disabled | All boards (`http://` URLs only) |
| CPU mode | Board-specific | K3 cluster selection, or P550 1.8 GHz Linux limit (up from 1.6 GHz) |
| DDR ECC | Disabled | Supported EIC7700 boards |
| RVA23U64 emulation | Instructions only | K1 and SG2044. Keeps the native ISA list in the Linux device tree. |
| Large BAR | Disabled | SG2044 |

Inside Setup, **Restore Defaults** reloads the stored values and discards
unsaved edits.

## UEFI variable overrides

External programs can write optional UEFI variables that override stored
platform defaults. A valid override takes priority over values saved in Setup.
Setup indicates on screen when an override is active. Select **Clear UEFI
overrides** and reboot to return to the stored defaults.

## Where settings are stored

| Platform | Persistent settings location | Behavior on Firmware Update |
| --- | --- | --- |
| K1 (Banana Pi BPI-F3) | Two records in `eMMC boot0` | Preserved by Firmware Update and Fastboot `firmware` when the Ruyi layout marker is valid |
| K1 (Orange Pi RV2) | Two records in SPI NOR (above 4 MiB) | Preserved by Firmware Update and Fastboot `firmware` |
| K3, Unmatched, P550, Megrez, StarPro64 | Two records in SPI NOR | Preserved by Firmware Update and Fastboot `firmware` |
| D560 | `PlatformDefaults` UEFI variable on die 0 SPI (`spi0`) | Preserved by Firmware Update and Fastboot `firmware` |
| SG2042 | `PlatformDefaults` UEFI variable in `ruyi-vars` on `SPI1` | Preserved by Firmware Update (reset by Pisces OpenBMC install) |
| SG2044 | `ruyi-vars` on `SPI0` | Setup preserves the 576 KiB store. |

On SG2044, migrating an older layout resets boot entries and
`PlatformDefaults`. [Direct OpenBMC updates](sg2044/INSTALL.txt)
on the SRD3-12 also reset both.

K3, Unmatched, P550, Megrez, StarPro64, and K1 (`eMMC boot0` on BPI-F3) keep
their settings even without nonvolatile runtime UEFI variables.

On K1, SG2042 and SG2044, microSD recovery ignores saved settings and uses
temporary UEFI variables. K1 and SG2044 use **Instructions only** in recovery.
Boot the installed firmware to use saved settings. On K1, Platform Settings
are read-only in recovery.

## Pre-configuring an installation image

K1, D560, SG2042, and SG2044 do not use offline image editing. Boot the
installed firmware on those boards and configure defaults in Setup.

On K3, Unmatched, P550, Megrez, and StarPro64, use `settings.py` from the same
release package as `normal-spi.bin` to inspect or change initial defaults
before flashing.

To inspect an image's current defaults:

```sh
python3 settings.py normal-spi.bin
```

To write a copy with driver emulation, PXE, and HTTP Boot disabled by default:

```sh
python3 settings.py normal-spi.bin \
  --default-emulation disabled \
  --default-pxe disabled \
  --default-http disabled \
  --output-dir configured
```

`settings.py` leaves the input image unchanged. It writes the modified image
and a matching `SHA256SUMS` file into `configured/`. Omitted flags keep their
existing defaults.

## First installation and later updates

Always use scripts, recovery loaders, and firmware images from the same release
package.

### First installation or layout migration

On SG2042 (single-socket) and SG2044, boot from the recovery microSD card and
install the SPI image through **Firmware Update** in Setup. On Milk-V Pioneer,
complete the kernel upgrade noted in the package guide before booting the card.
Boot into the installed SPI firmware before saving persistent defaults.

On the five boards below, reflash once using the board guide when installing
Ruyi Firmware for the first time or migrating from an older record format:

| Board | First-time installation procedure |
| --- | --- |
| [K3](k3/INSTALL.txt) | Load both stages through BootROM USB recovery. |
| [Megrez](megrez/INSTALL.txt) | Start UEFI from USB recovery, then write SPI with Firmware Update or USB Fastboot. |
| [StarPro64](starpro64/INSTALL.txt) | Start UEFI from USB recovery, then install with Firmware Update. |
| [Unmatched](unmatched/INSTALL.txt) | Program SPI over JTAG. Clear any old UEFI overrides in Setup afterwards to use the new defaults. |
| [P550](p550/INSTALL.txt) | Start UEFI via UART and JTAG recovery, then run Firmware Update (which seeds image defaults when no valid records exist). |

On K3, the final step in RAM recovery erases all of SPI0, including
boot entries and settings. Use `fastboot flash spi0 normal-spi.bin`.
If you prepared a custom image above, use `configured/normal-spi.bin`
for both the second stage and the SPI write.

### Routine updates

Routine updates through **Firmware Update** in Setup or `fastboot flash
firmware` preserve valid platform defaults, CPU mode, and DDR ECC already
stored on the board. On the BPI-F3, a missing or invalid Ruyi boot0 layout
marker resets Platform Settings. On K3, the next boot regenerates the DDR
training cache.

Because updates keep stored settings, editing an update image with
`settings.py` does not replace values already saved on the board. Change
installed defaults in Setup or through a tool that calls the platform settings
protocol.

For **Firmware Update** in Setup, put the image and its matching
`SHA256SUMS` in one directory on a FAT volume. Use `normal-boot0.bin` on
the BPI-F3, `firmware.bin` on D560, or `normal-spi.bin` on single-flash
SPI boards, including the Orange Pi RV2. The updater checks the SHA-256
digest before writing and verifies the data by readback. Dual-socket
SG2042 Pisces uses [OpenBMC](sg2042/INSTALL.txt) for updates.

## Build options

`X64EMU_ENABLE` controls whether the firmware build includes the MultiArch UEFI
driver emulator and the bundled AMD ARM64 GOP (`TRUE` by default on all
boards). `EMULATION_ENABLE` sets the initial runtime state (`TRUE` by default
in both `RELEASE` and `DEBUG` builds) while keeping the emulator available in
Setup when set to `FALSE` alone.

| Build flags | Initial emulation state | Option in Setup |
| --- | --- | --- |
| `X64EMU_ENABLE=TRUE EMULATION_ENABLE=TRUE` (default) | Enabled | Available |
| `X64EMU_ENABLE=TRUE EMULATION_ENABLE=FALSE` | Disabled | Available |
| `X64EMU_ENABLE=FALSE` | Disabled | Hidden |

Saved settings and UEFI variable overrides still take priority whenever the
emulator is compiled in.

When building P550, Megrez, and StarPro64 together with
`make BOARD=eic7700 package`, pass `X64EMU_ENABLE` and `EMULATION_ENABLE` on
that command. All three packages share one UEFI payload and require matching
build metadata.
