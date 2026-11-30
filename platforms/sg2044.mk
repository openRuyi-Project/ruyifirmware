# SPDX-License-Identifier: MIT
EDK_PLATFORM := SG2044
EDK_DSC := SophgoPlatformPkg/SG2044/SG2044.dsc
FD_FILE := SG2044.fd
COREBOOT_CONFIG := config.sophgo_srd3_10
COREBOOT_CROSS_COMPILE := $(CROSS_COMPILE)
SBI_ADDRESS := 0x80000000
PAYLOAD_ADDRESS := 0x80200000
SOPHGO_BOARD_DTS := $(ROOT)/platforms/sg2044/srd3-10.dts
SOPHGO_DTBS := sg2044-sophgo-srd3-10
SOPHGO_BOOT_FIRMWARE := $(ROOT)/platforms/sg2044/fsbl.bin
SOPHGO_SPI_PACKER := platforms/sg2044/spi.py
SOPHGO_SD_DIRECTORY := riscv64
X64EMU_ENABLE := FALSE
PACKAGE_COMMON := --board-docs-only

SOPHGO_COMPAT_SBI := $(BUILD)/opensbi-rva23/platform/generic/firmware/fw_dynamic.elf
.PHONY: opensbi-rva23
normal: opensbi-rva23
opensbi-rva23:
	$(MAKE) -C "$(SOURCES)/opensbi" O="$(BUILD)/opensbi-rva23" PLATFORM=generic \
	  PLATFORM_DEFCONFIG=sg2044_rva23_defconfig CROSS_COMPILE="$(CROSS_COMPILE)" \
	  PLATFORM_RISCV_ISA="$(RISCV_ISA)" FW_TEXT_START=$(SBI_ADDRESS) FW_OPTIONS=$(SBI_FW_OPTIONS) -j$(JOBS)
