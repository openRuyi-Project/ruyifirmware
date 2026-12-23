# ESWIN D560

The **ESWIN D560** uses a dual-die ESWIN EIC7702X SoC with eight SiFive P550
cores. Both CPU clusters start at 1.8 GHz. PCIe slots `J30` and `J29` each
provide four lanes. Leave pins 1 and 2 open on jumpers `J12` and `J40` to use
those slots for PCIe add-in cards.

Follow [INSTALL.txt](INSTALL.txt) to update both dies together with one
`firmware.bin` image. Allow about 20 minutes for the first automatic
die-to-die (D2D) calibration, and stay with the board throughout calibration.

See [Platform defaults](../settings.md) for configuring **Firmware Setup**
options on D560.

## Building from source

```sh
make BOARD=eic7702 TARGET=RELEASE package
```

The release package is written to `dist/d560/RELEASE/`. For an offline build,
download the two vendor bootloader containers from the
[ESWIN bootloader release](https://github.com/eswincomputing/ebc7702-dev-board-ubuntu/releases/tag/2025.12.30)
and set `D560_ESWIN_DIR` to that local directory.
