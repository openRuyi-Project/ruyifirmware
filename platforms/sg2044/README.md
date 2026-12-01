# SG2044 first-stage firmware

`fsbl.bin` comes from [SOPHGO edk2-non-osi](https://github.com/sophgo/edk2-non-osi/blob/926f01905e601828212c754bad6ca4e9cd1e857f/Silicon/Sophgo/SG2044/Boot/fsbl.bin).
The build places this file at offset `0x81000` in the SPI0 image and at
`riscv64/fsbl.bin` on the recovery microSD card. Both images also contain
`zsbl.bin`, the coreboot image with OpenSBI and UEFI.
