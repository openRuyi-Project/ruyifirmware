# SiFive HiFive Premier P550

Ruyi Firmware boots the ESWIN EIC7700X on the HiFive Premier P550 through
coreboot, OpenSBI, and EDK2. The 8 MiB `normal-spi.bin` image fits boards with
either 8 MiB or 16 MiB of SPI flash, and `RELEASE` and `DEBUG` packages use the
same installation procedure. See [INSTALL.txt](INSTALL.txt) for SPI updates and
UART and JTAG recovery.

## Console, display, and storage

Connect to channel C of the onboard FT4232 debug controller at **115200 baud,
8N1, no flow control**. Press **F2** at startup for **Firmware Setup** or
**F12** for **Boot Manager**. A compatible PCIe graphics card can also provide
a graphical console. Setup uses an **80 by 25** character grid on both the
serial console and graphical displays (scaled to fill the active GOP
resolution).

- When testing video output through a USB video capture card, see the
  [capture-card sample results](../display-testing.md).
- If a PCIe card fails to establish a link, see
  [PCIe power checks](pcie-power.md).

SATA disks appear in both Boot Manager and the UEFI Shell.

### Dual-role USB-A port and Fastboot

During normal operation, the dual-role USB-A port runs in **host mode**. Enter
**USB Fastboot** on the board before connecting a download cable to another
computer. Disconnect that cable before pressing **Esc** to leave Fastboot so
the port returns safely to host mode.

Fastboot exposes the eMMC user area as `mmc0`, the eMMC hardware boot
partitions as `mmc0boot0` and `mmc0boot1`, and the microSD card as `mmc1`. The
eMMC boot partitions remain accessible in the UEFI Shell, although UEFI omits
them from automatic boot entries.

## Platform Settings

Under **Platform Settings** in Setup (F2), configure driver emulation, network
boot, CPU frequency, and DDR ECC. Save your changes and reboot to apply them.

**UEFI driver emulation and network boot:** Packaged images enable x64 UEFI
driver emulation and disable PXE and HTTP Boot by default.

**1.8 GHz CPU mode:** The P550 enters UEFI at 1.6 GHz, and Linux scales up to
1.6 GHz by default. To unlock 1.8 GHz in Linux, select **Platform Settings >
CPU mode > Allow 1.8 GHz in Linux**, save, and reboot.

Both 1.6 GHz and 1.8 GHz require a 0.9 V CPU supply. On standard Rev 3.0 SoMs,
`GPIO94` selects 0.9 V through `R643`, `Q15`, and `R640`. On those modules, the
SCPU asserts 0.9 V before DDR training and switches the CPU PLL from 1.4 GHz to
1.6 GHz after the memory self-test. Verify that `R643`, `Q15`, and `R640` are
populated on your module, or supply a fixed-regulator device tree on boards
reworked for fixed 0.9 V.

**DDR ECC:** Disabled by default. Inline ECC reserves one-eighth of DRAM for
check bits (leaving 14 GiB on a 16 GiB board before other reservations) and
persists across firmware updates. UART and JTAG RAM recovery initializes DRAM
without ECC so you can still enter Setup and disable ECC if SPI boot fails.

**HTTP Boot setup:** Enable HTTP Boot in **Platform Settings**, save, and
reboot. Then open **Device Manager > Network Device List**, choose a port, and
open **HTTP Boot Configuration**. Enter an `http://` image URL and save to add
the entry to Boot Manager. Use `.efi` for EFI executables or `.iso` for ISO
images. When serving a raw Linux kernel named `Image`, configure the HTTP
server to send `Content-Type: application/efi`.

See [Platform defaults](../settings.md) for stored defaults, optional UEFI
variable overrides, and offline image configuration.

## Linux and hardware notes

- **PCIe and framebuffer conflict:** See [Linux issues](../linux-issues.md) if
  the kernel logs a `BOOTFB` resource collision on a PCIe host bridge.
- **Fan control drivers:** Each firmware package records its pinned Linux DTB
  revision in `source-revisions.txt`. The P550 device tree uses `pwm-fan` to
  control fan speed and `eic7700-fan` to read tachometer feedback, so the OS
  needs both drivers plus a DesignWare (`DWC`) PWM driver supporting normal
  polarity.
- **Board documentation and schematics:** See the
  [SiFive HiFive Premier P550 page](https://www.sifive.com/boards/hifive-premier-p550).

## Build from source

Install the [build dependencies](https://github.com/openRuyi-Project/ruyifirmware/blob/ruyi/ci/install-deps.sh),
then run from the repository root:

```sh
make BOARD=p550 prepare
make BOARD=p550 TARGET=RELEASE package
```

To build packages for **P550, Megrez, and StarPro64** together, run
`make BOARD=eic7700 TARGET=RELEASE package`. All three images share one EDK2
payload, and coreboot passes each board's device tree to UEFI at startup.
Packages are written to `dist/<board>/RELEASE`. Follow
[INSTALL.txt](INSTALL.txt) for installation and recovery.

### DDR initialization build notes

The build compiles a single DDR program supporting both normal and inline-ECC
operation. At build time, the tooling reads `sifive,hifive-premier-p550` from
the firmware DTB's root `compatible` property to select P550 memory wiring
(`model` is used only as a display name). At boot time, the DDR program reads
the ECC selection saved in Setup. Every boot trains DRAM, and boots with ECC
enabled also initialize DRAM data and check bits.

The DDR build links vendor PHY microcode together with reference code for
register setup, UART output, and memory checks. See
[DDR sources and licensing](https://github.com/openRuyi-Project/ruyifirmware/tree/ruyi/platforms/eic7700/ddr)
for details.
