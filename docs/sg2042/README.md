# SOPHGO SG2042

Use the `sg2042` package for Milk-V Pioneer or a single-socket EVB.
Use `sg2042-pisces` for SOPHGO Pisces SRA1-20. The two packages have
different boot images. See [installation instructions](INSTALL.txt).

| Board ID | Board | Device tree |
| --- | --- | --- |
| `0x02` | SOPHGO EVB v1 | `sg2042-evb-v1.dtb` |
| `0x03` | Milk-V Pioneer | `sg2042-milkv-pioneer.dtb` |
| `0x04` | SOPHGO Pisces SRA1-20 | `sg2042-sophgo-pisces.dtb` |
| `0x05` | SOPHGO EVB v2 | `sg2042-evb-v2.dtb` |

Coreboot selects the named device tree by board ID. It updates the
memory ranges and CPU status before handing the tree to OpenSBI and
EDK II. The operating system receives this tree from UEFI.

## Dual-socket Pisces

SOPHGO Pisces SRA1-20 has two SG2042 sockets, up to 128 C920V1 harts
and eight DDR channels. Download the **sg2042-pisces** package.

Follow [Install through OpenBMC](INSTALL.txt) to write the same
`normal-spi.bin` to SPI1 on socket 0 and SPI3 on socket 1. Run the
commands from the extracted package on a Linux workstation.
Installation resets UEFI variables and selects **Compact**.

UEFI reserves both boot flashes. The single-flash **Firmware Update**
action is unavailable on Pisces. For SD recovery, write the same
`recovery-sd.img` to each socket's boot card.

### Linux and memory layout

Build Linux with `CONFIG_NUMA=y`, `CONFIG_NR_CPUS` at least 128 and
`CONFIG_NODES_SHIFT` at least 3 for all eight NUMA nodes.
Use **Compact** with openRuyi Linux `ruyi/v7.3.9-3`. Add
`pcie_ports=compat` to the kernel command line to leave the limited
MSI vectors available to endpoint devices.

| Memory layout | Socket 0 DDR base | Socket 1 DDR base | Capacity |
| --- | --- | --- | --- |
| Compact (default) | 0 | 64 GiB | Four 16 GiB channels per socket. Each channel needs at least 16 GiB installed. |
| High memory | 0 | 512 GiB | Installed capacity of each mapped channel. |

Compact mode maps 128 GiB. The PCIe aperture from 3 to 4 GiB leaves
127 GiB before firmware reservations. SMBIOS reports installed capacity
separately. Both modes use the same DTB. Firmware updates the memory
nodes and NUMA assignments at boot.

High memory requires a kernel with RV64 HIGHMEM and EFI support for
Pisces memory above the Sv39 direct map. The Linux tag above lacks
these two extensions. With a compatible kernel, select **Platform Settings**
and **Dual-socket memory layout**. Save the setting and
power-cycle both sockets together. Without a usable SPI1 variable
store the board boots in compact mode.

### PCIe and boot devices

Each socket exposes a Microchip Switchtec PFX PM40052 on its PCIe root
port. The PM40052 is a 52-lane PCIe Gen 4 switch with PCI ID `11f8:4052`.
The NVMe drives are downstream of the switch on socket 0.
[Microchip Switchtec PFX Gen 4 product brief](https://www.microchip.com/content/dam/mchp/documents/DCS/ProductDocuments/Brochures/00002866D.pdf)

UEFI enumerates the SD and eMMC controllers on socket 0. Linux can
use the controllers on both sockets.

The ASPEED AST2600 BMC provides the remote KVM console. Its VGA
function appears on the host PCIe bus as `1a03:2000`.

## Milk-V Pioneer debug headers

### Header pinouts

View the component side with the rear Ethernet ports on the left.
J2007 and J10 sit below the PCIe slots. On both headers, the square pad
`[1]` is at the upper right. The odd-numbered row faces the PCIe slots.
Milk-V labels J2007 as 19 and J10 as 21 in its
[board overview](https://milkv.io/docs/pioneer/#hardware).

**J2007 · UART0 to UART3 · 3.3 V.** Signals are named from the board's
side. For example, TX1 is the board's transmit pin for UART1.

```text
PCIe slots
   GND  RTS1  CTS1   RX1   TX1   GND  RTS0  CTS0   RX0   TX0   3V3   3V3
    23    21    19    17    15    13    11     9     7     5     3   [1]
    24    22    20    18    16    14    12    10     8     6     4     2
   GND  RTS3  CTS3   RX3   TX3   GND  RTS2  CTS2   RX2   TX2   3V3   3V3
Board edge
```

**J10 · C920V1 JTAG1 · 1.8 V.** Pin 1 supplies the board's 1.8 V
reference to the probe. NC means no connection. Pin 2 is labelled VCC
on the connector symbol and has no board connection. Pin 11 is RTCK.
The schematic marks its link to TCK as unpopulated.

```text
PCIe slots
     NC     NC  nSRST    TDO   RTCK    TCK    TMS    TDI  nTRST  VTref
     19     17     15     13     11      9      7      5      3    [1]
     20     18     16     14     12     10      8      6      4      2
    GND    GND    GND    GND    GND    GND    GND    GND    GND     NC
Board edge
```

**J90038 and J90039 · four-pin serial headers · 3.3 V.** Each row below
shows one header with its square pad on the left.

```text
Header             [1]       2           3           4
J90038 (RISC-V)     NC       UART0 TX    UART0 RX    GND
J90039 (MCU)        NC       MCU TX      MCU RX      GND
```

The [Pioneer v1.2 schematic](https://github.com/milkv-pioneer/pioneer-files/blob/main/hardware/milk-v_pioneer_SCH_v1.2.pdf)
shows J2005, U2009 and J90039 on sheet 4 and J2007, J10 and J90038 on
sheet 13.

### Use a serial console

Set a **3.3 V USB-to-TTL adapter** to **115200 baud, 8N1, no flow
control**. For logs, connect adapter GND and RX. For keyboard input,
also connect adapter TX. Leave the adapter's power lead disconnected.

| Console | Header | Adapter GND | Adapter RX to board TX | Adapter TX to board RX |
| --- | --- | --- | --- | --- |
| C920V1 (coreboot, UEFI and Linux) | J2007 UART0 | 13 | 5 | 7 |
| SCP (early boot and DRAM initialization) | J2007 UART1 | 13 | 15 | 17 |
| C920V1 (alternate UART0 header) | J90038 | 4 | 2 | 3 |
| Management MCU (power control) | J90039 | 4 | 2 | 3 |

### Connect an SWD probe to J2005

Use J2005 for the GD32E503VCT6 management MCU (U2009). It is the
six-pin header marked 24 in the [Pioneer board overview](https://milkv.io/docs/pioneer/overview).

Set the probe and the debugger to **SWD**. J2005 uses 3.3 V logic
and does not support four-wire JTAG. On probes that share SWD and
JTAG pins, TCK carries SWCLK and TMS carries SWDIO in SWD mode.

Disconnect the board's power supply, including standby power, before
wiring. Use the pin 1 marking next to J2005 to orient the connector.
A white dot can help locate pin 1. The schematic symbol does not show
the physical orientation. If you cannot confirm pin 1, stop before
connecting any wires.

| J2005 pin | Board signal | Probe pin | Connection |
| --- | --- | --- | --- |
| 1 | `TEST_MOD` | None | Leave open. |
| 2 | `GND` | GND | Required. Connect the probe and board grounds. |
| 3 | `MCU_SWCLK` | SWCLK (TCK) | Required. Connects to PA14 through R2024 (22 Ω). |
| 4 | `MCU_SWDIO` | SWDIO (TMS) | Required. Connects to PA13 through R2023 (22 Ω). |
| 5 | `MCU_NRST` | NRST | Optional. Recommended for hardware reset. |
| 6 | `VDD_MCU` | VTREF or VREF | 3.3 V reference. Connect only to a voltage-sense input. |

Connect pins 2, 3 and 4 at a minimum. If the probe has a VTREF or
VREF input, connect it to pin 6 for voltage sensing. **Never power
the board through pin 6.** Leave the probe's power output disconnected.
Restore power through the board's normal supply before starting the
debugger.

J90039, marked `MCU-DEBUG`, is the MCU serial console
(`MCU_USART1_TX` and `MCU_USART1_RX`). Use J2005 for SWD.

### Connect CKLink to J10

**J10 uses 1.8 V logic.** Set the CKLink Lite voltage-selection jumper
to **external VREF** before connecting it to the board.

**A home-built CKLink may drive 3.3 V even with VREF connected.**
This can damage the SG2042 JTAG inputs. Check the probe schematic to
confirm that VREF is an input. With a 1.8 V reference applied, verify
that TCK, TMS and TDI drive a 1.8 V high level before connecting those
signals to J10. If you cannot verify the output voltage, use a probe
rated for 1.8 V.

1. Connect CKLink GND to J10 pin 4 and CKLink VREF to pin 1. Leave the
   probe's target-power output disconnected.
2. Connect CKLink TDI to pin 5, TMS to pin 7, TCK to pin 9 and TDO to
   pin 13. Pins 3 (nTRST) and 15 (nSRST) can stay open for debugging.
3. Select a debugger that supports the XuanTie HAD protocol to connect
   to the C920V1 cores.

## EVB v2 display

The SOPHGO EVB v2 uses a Silicon Motion SM768 PCIe graphics controller.
With driver emulation enabled, the firmware can load an x64 UEFI GOP
from the controller's Option ROM if the ROM contains one.
**TODO:** integrate a native SM768 GOP.

## RTC

On Pioneer and both EVBs, UEFI reads the hardware clock once at boot on
I2C0, at address `0x68`. Pioneer uses a DS1307. Both EVBs use a
PT7C4307WE with the same calendar interface. UEFI initializes its
virtual clock from that reading. Later EFI time reads and writes use
the virtual clock. Linux can read and set the physical clock through
`rtc-ds1307`. Use the native RTC to change the time for the next boot.

If the hardware clock is stopped, the date is invalid, or the device
does not respond, the virtual clock starts at the last time saved by EFI SetTime. If no time
has been saved, it starts at the firmware build time. Check the RTC driver name in
`/sys/class/rtc/rtc*/name` to distinguish the physical clock from
`rtc-efi`.

I2C0 remains available to Linux on all three boards. On EVB v1 it also
serves the SMBus pins on PCIe slot 0. On EVB v2 it also serves the
ISL68127 voltage regulator. The EVB schematics label the RTC as U2001
and the I2C level shifter as U2003.

## Pioneer devices

| Hardware | UEFI driver or interface |
| --- | --- |
| ASM2824 PCIe switch and expansion slots | The SG2042 Cadence host driver publishes the enabled PCIe roots. PciBusDxe enumerates the bridges and endpoints. |
| Five SATA ports on the JMB585 | The EDK2 AHCI and ATA drivers use 32-bit DMA for this controller and publish Block I/O for attached disks. |
| Two M.2 M-key sockets | The EDK2 NVMe driver binds to NVMe drives. |
| USB 3 ports and front-panel header | The PCI xHCI and USB bus drivers support keyboards and mass storage. |
| microSD and eMMC module | The SG2042 driver configures the two DWC MSHC hosts. The SD and eMMC drivers use PIO for boot I/O. |
| Two 2.5 GbE ports | The native RTL8125B SNP driver uses each controller's own MAC address. EDK2 provides PXE and HTTP boot. |
| Display card | MultiArchUefiPkg can run supported EFI graphics drivers. A card with only a legacy video BIOS needs a compatible GOP to provide a UEFI display. |
| DS1307 RTC | UEFI samples the calendar at boot. Linux has native access to the RTC. |
| SPI flash | Setup updates SPI1. UEFI stores persistent variables in `ruyi-vars` on SPI1. SPI0 is available to Linux. |
| Serial console and power control | OpenSBI provides the debug console, reset and shutdown services. The SCP and board MCU handle power sequencing. |

Linux uses the handed-off DT for GPIO, fan control, sensors and the MCU.
The M.2 E-key connector exposes PCIe and USB. Preboot network support
depends on the installed card.

The Pioneer Box can also contain an Intel X540-T2. A card with an x64
UEFI network Option ROM can use the firmware emulator. **TODO:** add
Intel's native XGigUndiDxe driver for the X540.

## Build

Build on Ubuntu 26.04 with the distribution's RISC-V GCC. In release
`20261122`, its `libgcc.a` supplied a byte-swap routine that used
`rev8`. The C920V1 trapped on that instruction while reading the first
CBFS file header. The build now links coreboot with its own integer
helpers and omits the toolchain's `libgcc.a` from the coreboot stages.

From the repository root, set `board` for the target machine.

| Board | Shell command |
| --- | --- |
| Milk-V Pioneer or SOPHGO EVB | `board=sg2042` |
| SOPHGO Pisces SRA1-20 | `board=sg2042-pisces` |

Run the build in the same shell.

```sh
sudo bash ci/install-deps.sh
make BOARD="$board" prepare
make BOARD="$board" TARGET=RELEASE package
```

The build compiles the device trees from the pinned Linux source and
places the files in `dist/$board/RELEASE/`. The Pisces SPI image
contains the Pisces DTB by name and as `board.dtb` in CBFS. The SD
image contains the same two files in `/riscv64/`.

| File | Use |
| --- | --- |
| `recovery-sd.img` | Write the image to the entire SD card. |
| `normal-spi.bin` | Use Firmware Update on Pioneer and the EVBs. Use OpenBMC on Pisces. |

Use `TARGET=DEBUG` for boot diagnostics. See [INSTALL.txt](INSTALL.txt)
for installation and for using an existing FAT32 card.
See the [Milk-V Pioneer hardware overview](https://milkv.io/docs/pioneer/overview)
and the [board schematic](https://github.com/milkv-pioneer/pioneer-files/tree/main/hardware)
for the board connections.
