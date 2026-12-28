# SOPHGO SRD3-10 and SRD3-12 (SG2044)

The **SOPHGO SRD3-10** and **SRD3-12** share one unsigned SG2044 firmware
package (C920V2 cores). Firmware runs in CPU mode with no accelerator memory
reservation and uses the standard PCIe address map by default.

See [INSTALL.txt](INSTALL.txt) for microSD recovery, **Firmware Setup**
updates, and remote OpenBMC installation on the SRD3-12.

## Boot flow, board detection, and PCIe map

Connect to **`UART1` at 115200 baud, 8N1** for the UEFI serial console.

On either microSD or `SPI0`, the FSBL initializes DRAM and loads coreboot. The
coreboot image embeds both board device trees (compiled from the pinned Linux
source) and detects the board automatically:

1. Coreboot queries the BMC with an IPMI `Get Device ID` request over SSIF. A
   valid response selects the **SRD3-12** device tree.
2. If no BMC acknowledges the SSIF request address, coreboot reads register
   `0x00` at `I2C1` address `0x17`. Board type `0xb2` selects **SRD3-10**
   regardless of MCU firmware version. Both boards report `0xb2` in that
   register, so coreboot always checks SSIF first.
3. On any other probe error or an unknown type ID, coreboot reports the failure
   and halts before driving the PCIe reset lines.

OpenSBI and UEFI inherit the selected device tree. UEFI includes built-in NVMe,
AHCI, and xHCI drivers for PCIe storage and USB devices.

| Board | Linux PCI domains | Matching UEFI segments |
| --- | --- | --- |
| SRD3-10 and SRD3-12 | Domains `0` through `4` | Segments `0, 2, 4, 6, 8` |
| SRD3-12 extra root port (`PCIE2`) | Domain `5` | Segment `5` |

## Firmware Setup, graphics, and BMC video

Open **System Information** in Setup to inspect CPUs, memory, PCIe devices, and
storage.

**PCIe graphics:** Enable or disable **UEFI driver emulation** under **Platform
Settings** in Setup, then save and reboot. By default (`X64EMU_ENABLE=TRUE`),
builds include the x64 driver emulator and the AMD ARM64 GOP for supported GPUs
such as Polaris. See [Platform defaults](../settings.md) for how
`X64EMU_ENABLE` and `EMULATION_ENABLE` control build-time and initial runtime
behavior.

**SRD3-12 BMC display:** Firmware also drives the ASPEED BMC display
controller natively. On the SRD3-12, UEFI output appears on the local BMC
display and remote KVM console even without driver emulation.

### SRD3-12 serial console over OpenBMC

On your workstation, replace `BMC_IP` with the BMC address and log in.

```sh
ssh root@BMC_IP
```

In the BMC shell, select UART1 on CPU 0 and open the host console.

```sh
busctl set-property xyz.openbmc_project.Gpio \
  /xyz/openbmc_project/gpio/soluart \
  xyz.openbmc_project.Gpio.SolUart SolUartPortTransition s CPU0UART1
obmc-console-client
```

## SRD3-10 onboard Ethernet

Enable PXE or HTTP Boot on the onboard gigabit port under **Platform Settings**
in Setup, then save and reboot to see network entries in **Boot Manager**.
Enable the Motorcomm PHY driver (`CONFIG_MOTORCOMM_PHY`) in Linux for this
port.

UEFI uses a valid MAC address from the device tree or Ethernet controller.
If neither provides one, SPI boot uses a locally administered unicast MAC
address from `SPI0`. UEFI generates and saves this address on first use
when the variable store is writable. MicroSD recovery skips this fallback.

## Platform Settings

SPI boot uses the 576 KiB `ruyi-vars` partition on `SPI0`. MicroSD recovery
ignores the SPI variable store and uses temporary UEFI variables.

Use **Firmware Update** in Setup to keep settings on the 576 KiB layout.
The [direct OpenBMC write](INSTALL.txt) on SRD3-12 resets boot entries
and settings even on this layout.

To use Setup with factory firmware or the older 192 KiB layout, boot
the new microSD recovery image. This installation resets boot entries
and settings.

Setup offers both options below only when `SPI0` has a writable variable
store. MicroSD recovery uses the standard PCIe layout and the
`Instructions only` mode. A valid setting saved on SPI takes precedence
when booting from SPI.

### RVA23U64 emulation

Select **Platform Settings > RVA23U64 emulation**, save, and reboot. User-mode
pointer masking (`Supm`) is unsupported.

| Setting | Behavior |
| --- | --- |
| `Disabled` | Use only the native C920V2 instruction set. |
| `Instructions only` (default) | Emulate missing RVA23U64 instructions while keeping the native ISA list in the Linux device tree. |
| `Instructions and Linux device tree` | Enable emulation and report the emulated extensions to Linux. |

### Large BAR

Select **Platform Settings > Large BAR** (`Disabled` by default), save, and
reboot. Enabling Large BAR expands UEFI segment 0's prefetchable window from 32
GiB to **128 GiB** at `0x4000000000` on one connector while disabling a
second connector in the board device tree:

| Board | Connector given the 128 GiB window | Connector disabled by Large BAR |
| --- | --- | --- |
| SRD3-10 | Physical slot 2 | Physical slot 1 |
| SRD3-12 | `PCIE3` | `PCIE1` |

A 64-bit prefetchable device BAR configured for 128 GiB consumes that entire
window. For a Resizable BAR device, UEFI requests space for the BAR size
currently active on the card. If UEFI cannot configure the 128 GiB window, it
restores the standard 32 GiB layout. Linux receives the PCIe layout that UEFI
used during enumeration. An OS loader that supplies its own DTB must match the
active PCIe layout and preserve the firmware-supplied ISA list.

## Linux `SPI0` reservation and clock requirement

UEFI reserves `SPI0` for runtime variables (such as `BootNext` and `BootOrder`),
while Linux retains `SPI1`. Firmware adds an always-on fixed-clock regulator
consumer to the DTB so Linux keeps the shared flash clock enabled when `SPI1`
is idle.

> **Important:** Build `CONFIG_REGULATOR_FIXED_VOLTAGE=y` directly into the
> Linux kernel. If built as a module (`=m`), Linux disables unused clocks
> before modules load, and runtime EFI variable writes fail until the driver
> binds. An OS loader that replaces the DTB must preserve both the `SPI0`
> reservation and this clock consumer.

## Building from source

Run these commands from the repository root:

```sh
make BOARD=sg2044 prepare
make BOARD=sg2044 TARGET=DEBUG package
```

The package in `dist/sg2044/DEBUG/` includes `normal-spi.bin` for `SPI0` and a
64 MiB `recovery-sd.img` for microSD. Use `TARGET=RELEASE` for a release build.
See [INSTALL.txt](INSTALL.txt) for flashing instructions.
