# SOPHGO SG2042 (Milk-V Pioneer, EVB v1/v2, and Dual-Socket Pisces)

SG2042 boards use two distinct release packages whose boot images are **not**
interchangeable. Follow [INSTALL.txt](INSTALL.txt) for microSD recovery, SPI
updates, and OpenBMC installation.

| Board ID | Board | Release package | Device tree selected |
| --- | --- | --- | --- |
| `0x02` | SOPHGO EVB v1 | `sg2042` | `sg2042-evb-v1.dtb` |
| `0x03` | Milk-V Pioneer | `sg2042` | `sg2042-milkv-pioneer.dtb` |
| `0x04` | SOPHGO Pisces SRA1-20 | `sg2042-pisces` | `sg2042-sophgo-pisces.dtb` |
| `0x05` | SOPHGO EVB v2 | `sg2042` | `sg2042-evb-v2.dtb` |

At startup, coreboot selects the device tree by board ID. It updates the DRAM
ranges and active CPU harts before passing the tree to OpenSBI, EDK2, and the
operating system.

## Dual-socket Pisces

The **SOPHGO Pisces SRA1-20** combines two SG2042 sockets, up to 128 C920V1
harts, and eight DDR channels. Always download the **`sg2042-pisces`** package.

Follow [Part 2 of INSTALL.txt](INSTALL.txt) to update Pisces from the
OpenBMC shell. Start with the host off. The flash chips need host power
during programming, but the host does not need to boot UEFI or Linux.

The BMC uses one SPI controller with two chip selects. Write the same
`normal-spi.bin` from the Pisces package to both chips.

| Host socket | Host flash | BMC device | BMC flash label |
| --- | --- | --- | --- |
| 0 | `SPI1` | `spi1.0` | `image-host0` |
| 1 | `SPI3` | `spi1.1` | `image-host1` |

Flashing resets UEFI boot entries and settings. The next boot uses the
**Compact** memory layout. Pisces does not offer **Firmware Update** in
**Firmware Setup**.

For microSD recovery, write the same `recovery-sd.img` to both boot cards.

### Linux kernel requirements and memory layout

Build Linux with `CONFIG_NUMA=y`, `CONFIG_NR_CPUS` set to at least `128`, and
`CONFIG_NODES_SHIFT` set to at least `3` for all eight NUMA nodes. Add
`pcie_ports=compat` to the Linux kernel command line so root ports leave the
limited MSI vectors available to endpoint devices.

| Memory layout | Socket 0 DDR base | Socket 1 DDR base | Mapped capacity |
| --- | --- | --- | --- |
| **Compact** (default) | `0` | `64 GiB` | 128 GiB total (four 16 GiB channels per socket, requiring at least 16 GiB installed per channel) |
| **High memory** | `0` | `512 GiB` | Full installed capacity of each populated channel |

Use **Compact** mode with openRuyi Linux `ruyi/v7.3.9-3`. After carving out the
3 to 4 GiB PCIe aperture, 127 GiB remains available before firmware
reservations, while SMBIOS still reports full installed DIMM capacities.

**High memory** mode requires a kernel with RV64 `HIGHMEM` and Pisces EFI
support above the Sv39 direct map (not included in `ruyi/v7.3.9-3`). With a
compatible kernel, select **Platform Settings > Dual-socket memory layout** in
Setup, save, and cold-cycle both sockets together. Without a usable `SPI1`
variable store, the board boots in Compact mode. Both layouts share one base
DTB, with firmware updating the memory and NUMA nodes at boot.

### Pisces PCIe, storage, and BMC video

Each socket's PCIe root port connects to a 52-lane Microchip Switchtec PFX
`PM40052` PCIe Gen 4 switch (`11f8:4052`,
[product brief](https://www.microchip.com/content/dam/mchp/documents/DCS/ProductDocuments/Brochures/00002866D.pdf)).
The onboard NVMe bays sit downstream of the switch on socket 0.

UEFI enumerates the microSD and eMMC controllers on socket 0, whereas Linux can
use the controllers on both sockets. The ASPEED AST2600 BMC provides the remote
KVM console, exposing its VGA function on the host PCIe bus as `1a03:2000`.

## Single-socket hardware notes (Pioneer and EVB v1/v2)

### Milk-V Pioneer device support

| Hardware | UEFI and OS behavior |
| --- | --- |
| ASM2824 PCIe switch and slots | SG2042 Cadence host driver exposes enabled PCIe roots, and `PciBusDxe` enumerates bridges and endpoints. |
| Five SATA ports (JMB585) | EDK2 AHCI and ATA drivers use 32-bit DMA and expose Block I/O for attached disks. |
| Two M.2 M-key sockets | Standard EDK2 NVMe driver support. |
| USB 3 ports and front header | PCIe xHCI and USB bus drivers support keyboards and USB mass storage. |
| microSD and eMMC | SG2042 DWC MSHC driver using PIO transfers for boot I/O. |
| Two 2.5 GbE ports (RTL8125B) | Native SNP driver using each controller's MAC address, with EDK2 PXE and HTTP Boot. |
| Display card | `MultiArchUefiPkg` runs supported EFI graphics drivers (cards with only a legacy video BIOS need a compatible GOP for UEFI video). |
| DS1307 RTC | Sampled once by UEFI at boot and accessed natively by Linux via `rtc-ds1307`. |
| SPI flash | Setup updates `SPI1` and stores persistent variables in `ruyi-vars` on `SPI1`, while `SPI0` remains available to Linux. |
| Serial console and power | OpenSBI provides console, reset, and shutdown services, while the SCP and board MCU handle power sequencing. |

Linux uses the handed-off DTB for GPIO, fan control, hardware sensors, and the
MCU. The M.2 E-key connector exposes PCIe and USB, so preboot network support
depends on the installed card. The Pioneer Box can also include an Intel
X540-T2 10GbE card, and any PCIe card with an x64 UEFI network Option ROM can
use the firmware emulator. **TODO:** Add Intel's native `XGigUndiDxe` driver
for the X540.

### EVB v2 onboard graphics

The SOPHGO EVB v2 includes a Silicon Motion SM768 PCIe display controller. When
UEFI driver emulation is enabled, firmware can load an x64 UEFI GOP from the
SM768 Option ROM if the ROM contains one. **TODO:** Integrate a native RISC-V
SM768 GOP.

### Real-time clock (Pioneer and EVB v1/v2)

At boot, UEFI reads the hardware clock once on `I2C0` at address `0x68`
(`DS1307` on Pioneer, register-compatible `PT7C4307WE` on EVB v1 and v2) to
initialize its virtual clock. Later EFI runtime time calls read and update only
the virtual clock. If the hardware clock is stopped, holds an invalid date, or
does not respond, the virtual clock starts at the last timestamp saved via EFI
`SetTime` (or at the firmware build time if no timestamp was saved).

Under Linux, read and set the physical clock through `rtc-ds1307` (check
`/sys/class/rtc/rtc*/name` to distinguish it from `rtc-efi`). `I2C0` stays
available to Linux on all three boards. On EVB v1 `I2C0` also serves the SMBus
pins on PCIe slot 0, and on EVB v2 it also serves the `ISL68127` voltage
regulator. The EVB schematics label the RTC `U2001` and the I2C level shifter
`U2003`.

## Milk-V Pioneer debug headers

### Header locations and pinouts

View the component side of the Pioneer board with the rear Ethernet ports on
the left. `J2007` and `J10` sit along the bottom edge below the PCIe slots
(labelled `19` and `21` in Milk-V's
[board overview](https://milkv.io/docs/pioneer/#hardware)). On both headers,
the square pad `[1]` is at the upper right, and the odd-numbered row faces the
PCIe slots.

See the [Pioneer v1.2 schematic](https://github.com/milkv-pioneer/pioneer-files/blob/main/hardware/milk-v_pioneer_SCH_v1.2.pdf)
(sheet 4 for `J2005`, `U2009`, and `J90039`, and sheet 13 for `J2007`, `J10`,
and `J90038`).

**`J2007`: UART0 through UART3 (3.3 V logic, named from the board's side):**

```text
PCIe slots
   GND  RTS1  CTS1   RX1   TX1   GND  RTS0  CTS0   RX0   TX0   3V3   3V3
    23    21    19    17    15    13    11     9     7     5     3   [1]
    24    22    20    18    16    14    12    10     8     6     4     2
   GND  RTS3  CTS3   RX3   TX3   GND  RTS2  CTS2   RX2   TX2   3V3   3V3
Board edge
```

**`J10`: C920V1 JTAG1 (1.8 V logic):**
Pin 1 supplies the board's 1.8 V reference (`VTref`) to the probe. `NC` pins
have no board connection (including pin 2, which the connector symbol labels
`VCC`), and pin 11 (`RTCK`) has an unpopulated link to `TCK`.

```text
PCIe slots
     NC     NC  nSRST    TDO   RTCK    TCK    TMS    TDI  nTRST  VTref
     19     17     15     13     11      9      7      5      3    [1]
     20     18     16     14     12     10      8      6      4      2
    GND    GND    GND    GND    GND    GND    GND    GND    GND     NC
Board edge
```

**`J90038` and `J90039`: 4-pin 3.3 V serial headers (square pad `[1]` on the left):**

```text
Header             [1]       2           3           4
J90038 (RISC-V)     NC       UART0 TX    UART0 RX    GND
J90039 (MCU)        NC       MCU TX      MCU RX      GND
```

### Connecting a 3.3 V USB-to-TTL serial adapter

Set a **3.3 V USB-to-TTL adapter** to **115200 baud, 8N1, no flow control**.
Connect adapter `GND` and `RX` for boot logs, add adapter `TX` for keyboard
input, and leave the adapter's power lead disconnected:

| Console | Header | Adapter `GND` | Adapter `RX` (to board `TX`) | Adapter `TX` (to board `RX`) |
| --- | --- | --- | --- | --- |
| C920V1 (coreboot, UEFI, and Linux) | `J2007` UART0 | Pin 13 | Pin 5 | Pin 7 |
| SCP (early boot and DRAM initialization) | `J2007` UART1 | Pin 13 | Pin 15 | Pin 17 |
| C920V1 (alternate 4-pin UART0) | `J90038` | Pin 4 | Pin 2 | Pin 3 |
| Management MCU (power control) | `J90039` | Pin 4 | Pin 2 | Pin 3 |

### Connecting an SWD probe to `J2005` (Management MCU)

Use `J2005` (marked `24` in the
[Pioneer board overview](https://milkv.io/docs/pioneer/overview)) for the
`GD32E503VCT6` management MCU (`U2009`). Do not confuse it with `J90039`
(`MCU-DEBUG`), which carries the MCU UART console (`MCU_USART1_TX` and
`MCU_USART1_RX`).

Set your probe and debugger to **SWD** mode. `J2005` uses 3.3 V logic and does
not support four-wire JTAG. On probes that share SWD and JTAG pins, `TCK`
carries `SWCLK` and `TMS` carries `SWDIO` in SWD mode.

Disconnect the board's ATX power supply completely (removing standby power)
before wiring. Locate pin 1 from the silkscreen mark or white dot next to
`J2005`, and stop if you cannot confirm pin 1 (the schematic symbol does not
show physical orientation):

| `J2005` pin | Board signal | Probe pin | Connection notes |
| --- | --- | --- | --- |
| 1 | `TEST_MOD` | None | Leave open. |
| 2 | `GND` | `GND` | **Required.** Connect probe and board grounds. |
| 3 | `MCU_SWCLK` | `SWCLK` (`TCK`) | **Required.** Connects to `PA14` through `R2024` (22 ohm). |
| 4 | `MCU_SWDIO` | `SWDIO` (`TMS`) | **Required.** Connects to `PA13` through `R2023` (22 ohm). |
| 5 | `MCU_NRST` | `NRST` | Optional, recommended for hardware reset. |
| 6 | `VDD_MCU` | `VTREF` or `VREF` | 3.3 V reference. Connect **only** to a voltage-sense input. |

Connect pins **2, 3, and 4** at a minimum, plus pin **6** if your probe has a
`VTREF` sense input. **Never power the board through pin 6**, and leave the
probe's target-power output disconnected. Restore power through the normal ATX
supply before starting the debugger.

### Connecting a CKLink probe to `J10` (SG2042 JTAG)

> **Warning (1.8 V logic):** Set the CKLink Lite voltage jumper to **external
> `VREF`** before connecting to `J10`. A home-built CKLink probe may still
> drive **3.3 V** outputs even with `VREF` connected, which can damage the
> SG2042 JTAG inputs. Check the probe schematic to confirm that `VREF` is an
> actual reference input. Apply 1.8 V to `VREF` and verify a 1.8 V high level
> on `TCK`, `TMS`, and `TDI` before connecting to `J10`, or use a commercial
> probe rated for 1.8 V.

| CKLink pin | `J10` pin | Connection notes |
| --- | --- | --- |
| `VREF` | Pin 1 (`VTref`) | Required 1.8 V reference (leave probe target-power output open) |
| `GND` | Pin 4 (`GND`) | Required common ground |
| `TDI` | Pin 5 (`TDI`) | Required |
| `TMS` | Pin 7 (`TMS`) | Required |
| `TCK` | Pin 9 (`TCK`) | Required |
| `TDO` | Pin 13 (`TDO`) | Required |
| `nTRST`, `nSRST` | Pins 3, 15 | Optional (can stay open for debugging) |

Connect with a debugger that supports the XuanTie HAD protocol for C920V1
cores.

## Building from source

Build on Ubuntu 26.04 with the distribution's RISC-V GCC toolchain. In release
`20261122`, the toolchain's `libgcc.a` byte-swap routine emitted `rev8`, which
trapped on C920V1 when reading the first CBFS file header. The build now links
coreboot with its own integer helpers and omits `libgcc.a` from coreboot
stages.

From the repository root, set `board=sg2042` (Milk-V Pioneer or SOPHGO EVB) or
`board=sg2042-pisces` (SOPHGO Pisces SRA1-20), then run:

```sh
sudo bash ci/install-deps.sh
make BOARD="$board" prepare
make BOARD="$board" TARGET=RELEASE package
```

Set `TARGET=DEBUG` for verbose boot diagnostics. The build compiles device
trees from the pinned Linux source and writes packages to
`dist/$board/RELEASE/`. On Pisces, the DTB is stored both under its board name
and as `board.dtb` in CBFS and in `/riscv64/` on the microSD image.

| Output file | Purpose |
| --- | --- |
| `recovery-sd.img` | Write to an entire microSD card. |
| `normal-spi.bin` | Flash via **Firmware Update** on Pioneer and EVBs, or via OpenBMC on Pisces. |

See [INSTALL.txt](INSTALL.txt) for installation and updating an existing FAT32
microSD card, plus the
[Milk-V Pioneer hardware overview](https://milkv.io/docs/pioneer/overview) and
[board schematics](https://github.com/milkv-pioneer/pioneer-files/tree/main/hardware).
