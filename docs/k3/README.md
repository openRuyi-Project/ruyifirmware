# SpacemiT K3 (Pico-ITX and CoM260 IFX)

The **SpacemiT K3 Pico-ITX** and **CoM260 IFX** share one firmware image. At
startup, firmware reads the module EEPROM to select the matching board device
tree. UEFI supports UFS, NVMe, and USB storage. Press **F12** at boot to select
the NVMe drive in **Boot Manager** if a connected USB installer starts first.

- **Firmware flashing and USB RAM recovery:** [INSTALL.txt](INSTALL.txt)
- **EC firmware updates (Pico-ITX and DEB1 only):** [EC.txt](EC.txt)

## Serial console and Firmware Setup

Connect to the serial console at **115200 baud, 8N1, no flow control** using a
terminal with `xterm`-compatible key sequences (EDK2 `TTYTERM`). **Firmware
Setup** renders an **80 by 25** character grid on both the serial console and
graphical displays (scaled to fill the active GOP resolution).

At startup, press **F2** for Setup, **F9** for USB Fastboot, or **F12** for
Boot Manager. Inside Setup, **System Information** lists the detected CPUs,
memory, PCIe devices, and storage controllers.

## CPU modes

Under **Platform Settings** in Setup, choose which CPU clusters are active:

| Mode | Active cores | Vector (RVV) | Hypervisor | Reported CPU name |
| --- | --- | --- | --- | --- |
| `X100 only` (default) | 8 X100 | Enabled | Enabled | `k3` |
| `X100 + A100` | 16 (8 X100 and 8 A100) | Disabled | Disabled | `k3-x100-a100` |
| `A100 only` | 8 A100 | Enabled | Disabled | `k3-a100` |

Save and reboot to apply changes. Firmware updates preserve a valid CPU mode,
and system information tools such as `fastfetch` can read the reported CPU
name.

> **Important:** `X100 + A100` mode disables vector instructions across all
> cores. Boot 16-core mode only with an `RV64GC` (non-vector) userspace, and do
> **not** use an `RVA23U64` root filesystem.

## Graphics and UEFI driver emulation

Packaged images enable UEFI driver emulation by default. Change the stored
default under **Platform Settings** in Setup, then save and reboot. To change
the initial default in `normal-spi.bin` before flashing, use `settings.py` as
described in [INSTALL.txt](INSTALL.txt). Disabling emulation leaves PCIe
graphics cards uninitialized until the OS loads its native driver.

Firmware selects the graphics driver by PCI ID. Cards sold under the same
model name can have different PCI IDs.

| Example GPU | PCI ID | UEFI display driver |
| --- | --- | --- |
| Radeon R5 220 | `1002:68fa` | Bundled AMD ARM64 GOP 1.68 |
| Radeon RX 550 | `1002:699f`, `1002:67ff` | Bundled AMD ARM64 GOP 1.68 |
| Radeon RX 6400 | `1002:743f` | Onboard x64 UEFI Option ROM |

The bundled GOP is experimental. If it fails, firmware does not retry the
card's x64 GOP. Cards outside the replacement list use their onboard x64 GOP
when available. If the display stays blank, use the native K3 display port or
the serial console.
When testing video output through a USB video capture card, see the
[capture-card sample results](../display-testing.md).

## Network boot

PXE and HTTP Boot are built into every image and disabled by default. Enable
either method under **Platform Settings**, then save and reboot. HTTP Boot
supports plain `http://` URLs only (not HTTPS). Firmware updates preserve saved
network boot defaults.

## Operating systems

Ruyi Firmware does not support the SpacemiT vendor Linux kernel. Mainline Linux
support is provided on a best-effort basis.

- For the `BOOTFB` and PCIe host bridge resource conflict workaround, see
  [Linux issues](../linux-issues.md).
- For stored defaults, optional UEFI variable overrides, and offline image
  configuration, see [Platform defaults](../settings.md).

## DEB1 debug header pinouts

Only the **DEB1** carrier has this unshrouded 8-pin (2-row by 4-pin) JTAG
header. View it from the component side with the board edge at the top and the
mounting hole on the right:

```text
                Board edge

Upper row      GND    RST    TDI    TDO
                                                 ○ Mounting hole
Lower row      1V8    TMS    TCK    Unmarked
```

**JTAG (1.8 V logic):** Connect `GND`, `TDI`, `TDO`, `TMS`, and `TCK` to the
matching probe pins, leaving `RST` and the unmarked pin open for normal
debugging. If your probe uses an external voltage reference, select external
`VREF` mode and connect `VREF` to `1V8`. If your probe uses an internal 1.8 V
supply, leave `1V8` open. On a custom or DIY probe, verify that `TCK`, `TMS`,
and `TDI` drive 1.8 V before connecting them. A 3.3 V output can damage the
JTAG inputs.

**Serial console (3.3 V logic):** Set a separate 3.3 V USB-to-TTL adapter to
**115200 baud, 8N1, no flow control** and leave its power pin disconnected:

| Signal | Connection |
| --- | --- |
| Ground (required) | Board `GND` to adapter `GND` |
| Boot logs (required) | Board `TX` to adapter `RX` |
| Keyboard input (optional) | Adapter `TX` to board `RX` |

## Building from source

On Ubuntu 26.04, run:

```sh
git clone --recurse-submodules https://github.com/openRuyi-Project/ruyifirmware.git
cd ruyifirmware
sudo bash ci/install-deps.sh
make BOARD=k3 TARGET=RELEASE package
```

Set `TARGET=DEBUG` for extra serial diagnostics. Built packages are written to
`dist/k3/RELEASE/` or `dist/k3/DEBUG/`. Always pair `normal-spi.bin` and
`recovery-bootrom.bin` from the same package.

The build downloads the AMD ARM64 GOP driver from
[AMD](https://www.amd.com/en/resources/support-articles/release-notes/RN-AAR.html).
For offline builds, place `Arm64Gop_1_68.efi` in a local directory and set
`AMD_GOP_DIR` to that path.
