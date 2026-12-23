# SiFive HiFive Unmatched

Ruyi Firmware provides UEFI boot and **Firmware Setup** for the **SiFive HiFive
Unmatched A00**. It supports NVMe and USB storage, USB keyboards, and PCIe
graphics cards. Choose the `RELEASE` package for normal operation or `DEBUG`
for verbose serial diagnostics, and follow [INSTALL.txt](INSTALL.txt) to
program SPI or test firmware in RAM over JTAG.

## Serial console, Setup, and updates

Connect to the serial console at **115200 baud, 8N1, no flow control** using a
terminal with `xterm`-compatible keys (EDK2 `TTYTERM`). Setup renders an **80
by 25** character grid on both the serial console and graphical displays
(scaled to fill the active GOP resolution).

At startup, press **F2** for Setup or **F12** for **Boot Manager**. Inside
Setup, **System Information** lists the CPU, memory capacity, PCIe devices, and
storage drives.

### Updating from Setup

Once Ruyi Firmware is installed in SPI flash, you can update without JTAG. Copy
`normal-spi.bin` and its matching `SHA256SUMS` file into one directory on a
FAT-formatted USB drive or the NVMe EFI System Partition. Open **Firmware
Update** in Setup, select `normal-spi.bin`, and confirm. Wait for readback
verification to finish before rebooting. Updating through Setup preserves UEFI
variables and saved Platform Settings.

## Graphics and network boot

**Graphics and driver emulation:** Packaged images enable UEFI driver emulation
by default. Toggle the stored default under **Platform Settings** in Setup,
then save and reboot. Listed early AMD GPUs use the bundled ARM64 GOP 1.68
(experimental), while other cards run their onboard x64 UEFI Option ROM. When
testing video output through a USB video capture card, see the
[capture-card sample results](../display-testing.md).

**Network boot:** PXE and HTTP Boot are included in every image and disabled by
default. Enable either option under **Platform Settings**, then save and
reboot. HTTP Boot supports plain `http://` URLs only (not HTTPS).

## Operating systems

The SiFive FU740 does not implement RISC-V vector extensions. Use an operating
system and userspace built for **RV64GC**.

| Topic | Details |
| --- | --- |
| Default UEFI loader path | `\EFI\BOOT\BOOTRISCV64.EFI` |
| Linux serial console parameters | `console=ttySIF0,115200 earlycon=sbi` |
| PCIe and framebuffer conflict | See [Linux issues](../linux-issues.md) for the `BOOTFB` workaround |
| Stored settings and image tools | See [Platform defaults](../settings.md) |

## Building from source

On Ubuntu 26.04, run from the repository root:

```sh
sudo bash ci/install-deps.sh
make BOARD=unmatched TARGET=RELEASE package
```

Set `TARGET=DEBUG` to build a debug package. Output packages are written to
`dist/unmatched/RELEASE/` or `dist/unmatched/DEBUG/`. Use `normal-spi.bin` for
permanent SPI programming, and keep `recovery-bootblock.bin`,
`recovery-jtag.rom`, and the bundled OpenOCD Tcl scripts together from the same
package for JTAG RAM recovery.
