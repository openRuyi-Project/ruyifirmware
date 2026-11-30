# SOPHGO SG2044 SRD3-10

This firmware targets the SRD3-10 in CPU mode with no accelerator memory
reservation. The standard PCIe address map is the default. The image is unsigned.

Run these commands from the repository root:

```sh
make BOARD=sg2044 prepare
make BOARD=sg2044 TARGET=DEBUG package
```

The package in `dist/sg2044/DEBUG/` includes `normal-spi.bin` for SPI0
and a 64 MiB `recovery-sd.img` for microSD. Use `TARGET=RELEASE` for
the release build. See [installation instructions](INSTALL.txt).

On either medium, the FSBL initializes DRAM and loads coreboot.
Coreboot checks the board ID supplied by the FSBL, then loads the
SRD3-10 device tree, OpenSBI and UEFI. Setup uses UART1 at 115200 baud.

Coreboot starts PCIe link training on five slots. The UEFI segment
number is twice the Linux PCI domain. For example, physical slot 2
uses UEFI segment 0 and Linux domain 0. UEFI includes NVMe, AHCI and
xHCI drivers for PCI storage and USB devices.

## Ethernet

Use **Platform Settings** in Setup to enable PXE or HTTP boot on the
on-board Ethernet port. Save the setting and restart to see the network
entries in Boot Manager.

Enable the Motorcomm PHY driver (`CONFIG_MOTORCOMM_PHY`) in Linux for
the on-board gigabit port. UEFI uses a valid MAC address from the device
tree or the Ethernet controller. If both are missing, UEFI reads the local
unicast address saved in SPI0. On the first boot it generates and saves
one. This fallback requires writable SPI0 variable storage.

## Large BAR

In Setup, open **SG2044 Settings**, select **Large BAR**, save and restart.
The default is **Disabled**. Both settings use the same firmware image and the
same base device tree.

| Large BAR | Physical slot 1 | Physical slot 2 (UEFI segment 0) |
| --- | --- | --- |
| Disabled | Available | 32 GiB prefetchable window |
| Enabled | Disabled | 128 GiB prefetchable window |

UEFI changes the device tree before PCI enumeration and passes the same
layout to Linux. If the 128 GiB window cannot be configured, UEFI restores
the standard layout. An OS loader that supplies its own DTB must select
the matching PCIe layout. Use a PHY reset release delay of 50 ms on this
board.

At startup UEFI reads the setting from the board's SPI0 flash, independently
of the SD card. The `ruyi-vars` partition occupies the same blocks as the
variable volume in the original `SG2044.fd` partition.

After ExitBootServices, the OS can read persistent variables. Writes to
variables such as `BootNext` and `BootOrder` are write-protected.
The first boot can initialize the fault-tolerant write workspace.
