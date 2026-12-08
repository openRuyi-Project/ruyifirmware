# Platform defaults

Open **Firmware Setup** from the F12 boot menu, then select
**Platform Settings** to change UEFI driver emulation, PXE or HTTP Boot.
Save changes and restart to apply them.
An existing valid UEFI override still takes priority over saved defaults.

Programs can supply optional UEFI variable overrides. Setup reports when
an override is present. Select Clear UEFI overrides and restart to use
the stored defaults. Restore Defaults reloads the stored values and
cancels pending edits.

K3, Unmatched, P550, Megrez and StarPro64 store defaults in two SPI
records. They can save defaults even without nonvolatile UEFI variables.

D560 stores defaults in the `PlatformDefaults` UEFI variable on die 0
SPI (`spi0`). Firmware Update preserves this variable.

SG2042 and SG2044 store defaults in the `PlatformDefaults` UEFI variable.
Firmware Update preserves the `ruyi-vars` partition on SPI1 for SG2042
and on SPI0 for SG2044. With RAM-backed variables, changes last until reset.
On SG2044, **Platform Settings** also offers RVA23U64 emulation and Large BAR.

CPU mode and DDR ECC appear on boards that support them. Save and
restart to apply a change. On P550, Linux can select up to 1.6 GHz by
default. CPU mode raises the limit to 1.8 GHz. Both rates require a
0.9 V CPU supply.

## Build options

`X64EMU_ENABLE` controls whether the firmware includes the MultiArch
UEFI driver emulator and AMD ARM64 GOP. All boards default to
`X64EMU_ENABLE=TRUE` and `EMULATION_ENABLE=TRUE`.

| Build options | Initial UEFI driver emulation | Setup option |
| --- | --- | --- |
| `X64EMU_ENABLE=TRUE EMULATION_ENABLE=TRUE` | Enabled | Available |
| `X64EMU_ENABLE=TRUE EMULATION_ENABLE=FALSE` | Disabled | Available |
| `X64EMU_ENABLE=FALSE` | Disabled | Hidden |

Existing saved settings and UEFI overrides still apply when the
emulator is present. With `EMULATION_ENABLE=FALSE` alone, every board
includes the emulator with emulation initially disabled.

Use `make BOARD=eic7700 package` to build one UEFI image for P550,
Megrez and StarPro64. Set emulation options on that command so all three
packages use the options that produced the shared image.

## Configure an installation image

On D560, SG2042 and SG2044, set the defaults in UEFI Setup. On the other
boards, use the settings tool from the same release package as the image.
To inspect its defaults, run:

```sh
python3 settings.py normal-spi.bin
```

To create a copy with all three defaults disabled, run:

```sh
python3 settings.py normal-spi.bin --default-emulation disabled \
  --default-pxe disabled --default-http disabled --output-dir configured
```

The command writes the configured image and its SHA256SUMS file. It leaves
the input image unchanged. Options that you omit keep their existing
default value.

## First installation

On SG2042 and SG2044, boot the recovery SD card and install the SPI image
through Firmware Update. On Pioneer, follow the kernel upgrade instructions
in the package before booting the card. Start the installed firmware before
saving persistent defaults.

On the five boards listed below, reflash once when moving from the old
platform record format. Use the installation guide for your board.

- [K3](k3/INSTALL.txt): use BootROM recovery, then `fastboot flash spi0`.
- [Megrez](megrez/INSTALL.txt): start UEFI from the USB recovery disk,
  then write the image to SPI with Firmware Update or USB Fastboot.
- [StarPro64](starpro64/INSTALL.txt): start UEFI through USB recovery,
  then install the image with Firmware Update.
- [Unmatched](unmatched/INSTALL.txt): program the image through JTAG.
- [P550](p550/INSTALL.txt): use UART/JTAG recovery, then Firmware Update.
  The updater installs the image defaults when no valid records exist.

Keep tools and firmware from one package. Network boot is disabled by
default.

Unmatched retains UEFI variables outside the installation image. Clear
UEFI overrides in Setup if you want to use the installed defaults.

## Later updates

Normal Firmware Update and Fastboot firmware updates preserve valid
defaults already stored on the board. Changing the defaults in an update
image does not replace them. Change installed defaults in Setup, or use
a program that calls the platform settings protocol.

On D560, select `firmware.bin` in Firmware Update. On other boards,
select `normal-spi.bin`. Keep the matching SHA256SUMS in the same directory. It checks the image before writing and
verifies the written data. CPU settings and ECC selections are retained
when valid. DDR training caches are regenerated after a K3 firmware update.
