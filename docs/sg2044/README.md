# Sophgo SRD3-10 and SRD3-12

Both boards use the same SG2044 firmware package and have C920V2 cores.
The firmware runs in CPU mode with no accelerator memory reservation.
The standard PCIe address map is the default. The image is unsigned.

Run these commands from the repository root:

```sh
make BOARD=sg2044 prepare
make BOARD=sg2044 TARGET=DEBUG package
```

The package in `dist/sg2044/DEBUG/` includes `normal-spi.bin` for SPI0
and a 64 MiB `recovery-sd.img` for microSD. Use `TARGET=RELEASE` for
the release build. See [installation instructions](INSTALL.txt).

The coreboot image contains both board device trees compiled from the
pinned Linux source.

On either medium, the FSBL initializes DRAM and loads coreboot. Coreboot
selects the SRD3-12 device tree when it receives a valid IPMI Get Device ID
response over SSIF. Both boards report type `0xb2` in register `0x00` at
I2C1 address `0x17`. Coreboot uses this register only if the BMC does
not acknowledge the request address. In that case, type `0xb2` selects
SRD3-10 regardless of MCU firmware version. On any other probe error
or an unknown type, coreboot reports the failure and stops before driving
the PCIe reset lines. OpenSBI and UEFI use the selected device tree.
Setup uses UART1 at 115200 baud.

Linux PCI domains 0 through 4 correspond to UEFI segments 0, 2, 4, 6 and 8
on both boards. The SRD3-12 has a sixth root port at connector PCIE2.
This port uses Linux domain 5 and UEFI segment 5. UEFI includes NVMe,
AHCI and xHCI drivers for PCI storage and USB devices.

## UEFI Setup and graphics

Open **System Information** to view CPUs, memory, PCIe devices and
storage. To run a supported graphics driver, enable **UEFI driver
emulation** in **Platform Settings**. Save the setting and restart.
The default build includes the emulator and the AMD ARM64 GOP for
supported GPUs, including Polaris. All boards default to `X64EMU_ENABLE=TRUE`.
Set `EMULATION_ENABLE=FALSE` to keep the emulator and its Setup option
with emulation initially disabled. Existing saved settings take precedence.
Set `X64EMU_ENABLE=FALSE` explicitly to omit the emulator, its Setup option
and the AMD GOP.

The firmware also drives the ASPEED BMC display. On the SRD3-12, UEFI
output appears on the BMC display and its remote console without driver
emulation.

## SRD3-10 Ethernet

Use **Platform Settings** in Setup to enable PXE or HTTP boot on the
on-board Ethernet port. Save the setting and restart to see the network
entries in Boot Manager.

Enable the Motorcomm PHY driver (`CONFIG_MOTORCOMM_PHY`) in Linux for
the on-board gigabit port.

UEFI uses a valid MAC address from the device tree or the Ethernet
controller. If both are missing, UEFI reads the local unicast address
saved in SPI0. On the first boot it generates and saves one. This
fallback requires writable SPI0 variable storage.

## Platform Settings

Setup offers both options when SPI0 has a writable variable store. UEFI
uses the standard PCIe layout with RAM variables. Coreboot selects
native instructions if it cannot read a valid saved instruction mode.

### RVA23U64 emulation

In **Platform Settings**, select **RVA23U64 emulation**, save and restart.
Supm is unsupported.

| Setting | Behavior |
| --- | --- |
| Disabled (default) | Use the native instruction set. |
| Instructions only | Enable emulation. Linux sees the native ISA list. |
| Instructions and Linux device tree | Enable emulation and report the emulated extensions to Linux. |

### Large BAR

In **Platform Settings**, select **Large BAR**, save and restart.
The default is **Disabled**. UEFI adjusts the PCIe resources in the
device tree that coreboot selected for the board.

| Board | Connector with the 128 GiB window | Connector disabled by Large BAR |
| --- | --- | --- |
| SRD3-10 | Physical slot 2 | Physical slot 1 |
| SRD3-12 | PCIE3 | PCIE1 |

With Large BAR disabled, UEFI segment 0 has a 32 GiB prefetchable window.
Enabling Large BAR gives this segment a 128 GiB window at `0x4000000000`.
A 64-bit prefetchable device BAR configured for 128 GiB requires the
entire window. For a Resizable BAR, UEFI requests space for the size
already selected on the device.

Linux receives the PCIe layout that UEFI used for enumeration.
If the 128 GiB window cannot be configured, UEFI restores
the standard layout. An OS loader that supplies its own DTB must select
the matching PCIe layout and preserve the ISA list passed by the firmware.

At startup UEFI reads the setting from the board's SPI0 flash, independently
of the SD card. The `ruyi-vars` partition occupies the same blocks as the
variable volume in the original `SG2044.fd` partition.

UEFI reserves SPI0 for runtime variables such as `BootNext` and
`BootOrder`. Linux retains SPI1. The firmware adds an always-on clock
consumer to the DTB so the shared flash clock stays enabled when the
SPI1 driver releases it. Build `CONFIG_REGULATOR_FIXED_VOLTAGE` into the
kernel for this consumer. As a module it loads after Linux disables
unused clocks, and EFI variable writes fail until it binds. An OS loader that replaces the DTB must preserve both
the SPI0 reservation and its clock consumer.
