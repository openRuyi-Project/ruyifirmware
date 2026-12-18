# SpacemiT K3

The K3 Pico ITX and CoM260 IFX use the same firmware image. The firmware
reads the module EEPROM at startup and selects the board device tree.
UEFI supports UFS, NVMe and USB storage. Press F12 to select the NVMe
drive if a USB installer starts first.

See [installation instructions](INSTALL.txt) for flashing and USB RAM recovery.
The [EC update instructions](EC.txt) apply to Pico ITX and DEB1 only.

## Build

On Ubuntu 26.04, run:

```sh
git clone --recurse-submodules https://github.com/openRuyi-Project/ruyifirmware.git
cd ruyifirmware
sudo bash ci/install-deps.sh
make BOARD=k3 TARGET=RELEASE package
```

Use `TARGET=DEBUG` for more diagnostic output. Packages are written to
`dist/k3/RELEASE/` or `dist/k3/DEBUG/`. Use `normal-spi.bin` and
`recovery-bootrom.bin` from the same package.

## Setup

Press F2 for Setup, F9 for USB Fastboot or F12 for the boot menu.
System Information shows the CPU, memory, PCIe devices and storage.

The serial console uses TTYTERM at 115200 baud, 8N1, without flow control.
Use a terminal with xterm-compatible keys.
Setup uses 80 columns and 25 rows on the serial console and the display.
On the display, the grid fills the selected GOP resolution.

## DEB1 debug connections

Only the DEB1 has this 2×4 JTAG header. View it from the component side
with the board edge at the top and the mounting hole on the right.

```text
                Board edge

Upper row      GND    RST    TDI    TDO
                                                 ○ Mounting hole
Lower row      1V8    TMS    TCK    Unmarked
```

**JTAG (1.8 V).** If your probe uses external VREF, select that mode
and connect its VREF input to 1V8. If it uses an internal 1.8 V
supply, leave 1V8 open. With a home-built probe, check that TCK, TMS
and TDI drive 1.8 V before connecting them. A 3.3 V output can damage
the JTAG inputs.

Connect GND, TDI, TDO, TMS and TCK to the matching probe pins. Leave
RST (board reset) and the unmarked pin open for normal debugging.

**Serial console (3.3 V).** Use a separate USB-to-TTL adapter at 115200
baud, 8N1, with flow control off. For boot logs, connect GND to GND and
board TX to adapter RX. To type at the console, connect adapter TX to board RX.
Leave the adapter's power pin open.

## CPU modes

Open Platform Settings and select a CPU mode:

| Mode | Cores | Vector support | Hypervisor support | CPU name |
| --- | --- | --- | --- | --- |
| X100 only (default) | 8 X100 | Enabled | Enabled | `k3` |
| X100 + A100 | 16 | Disabled | Disabled | `k3-x100-a100` |
| A100 only | 8 A100 | Enabled | Disabled | `k3-a100` |

Save and restart to apply the selection. The CPU name is available to
system information tools such as fastfetch.

X100 + A100 mode requires userspace that can run without vector instructions,
such as RV64GC. Do not use an RVA23U64 root filesystem in this mode.
Firmware updates preserve a valid CPU selection.

## Graphics

The release image enables UEFI driver emulation. Change its stored default
in Platform Settings,
then save and restart. To change the initial setting before flashing, use
`settings.py` as described in [INSTALL.txt](INSTALL.txt).

| Graphics device | UEFI display driver |
| --- | --- |
| Supported early GCN, Polaris and Vega M cards | Included AMD ARM64 GOP 1.68 |
| Other cards, including RX6400 | Card's x64 UEFI driver |

Support for older AMD cards is experimental. If a card has no firmware
picture, use the native K3 display output or the serial console.
Disabling emulation leaves PCIe graphics to the operating system driver.

See [capture-card sample results](../display-testing.md) when testing
through a USB video capture device.

The AMD driver is obtained from [AMD](https://www.amd.com/en/resources/support-articles/release-notes/RN-AAR.html).
For an offline build, put `Arm64Gop_1_68.efi` in a directory and set
`AMD_GOP_DIR` to that directory.

## Network boot

PXE and HTTP Boot are included in every image. Their installation defaults
are disabled.
Open Platform Settings to enable either method. Save and restart to apply.
HTTP Boot supports `http://` URLs. HTTPS is not supported.
Firmware updates preserve the saved platform defaults.

## Operating systems

SpacemiT vendor Linux is not supported.
Linux mainline support is provided on a best-effort basis.

See [Linux issues](../linux-issues.md) for the firmware framebuffer and PCIe
resource conflict and its workaround.

See [Platform defaults](../settings.md) for settings, optional overrides
and installation-image configuration.
