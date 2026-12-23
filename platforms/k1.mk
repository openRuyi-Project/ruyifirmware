# SPDX-License-Identifier: MIT
EDK_PLATFORM := SpacemitK1
EDK_DSC := SpacemitPlatformPkg/K1/K1.dsc
FD_FILE := SPACEMITK1.fd
FD_SIZE := 0x400000
COREBOOT_CONFIG := config.spacemit_k1
COREBOOT_CROSS_COMPILE ?= $(CROSS_COMPILE)
SBI_ADDRESS := 0x0
PAYLOAD_ADDRESS := 0x00200000
K1_DTBS := k1-bananapi-f3 k1-orangepi-rv2
K1_COMPATIBLE_k1-bananapi-f3 := bananapi,bpi-f3
K1_COMPATIBLE_k1-orangepi-rv2 := xunlong,orangepi-rv2
DTB_SOURCE := arch/riscv/boot/dts/spacemit/%.dts
DTB_FILES := $(addsuffix .dtb,$(K1_DTBS))
DTB_COMPATIBLE = $(K1_COMPATIBLE_$(basename $(1)))
CBFS_DTB_NAME = $(1)
CBFS_REPLACE_DTB := FALSE
RECOVERY_METHOD := sd
SETTINGS_TOOL :=
SETTINGS_ABI_ARGS := --k1
PACKAGE_COMMON :=

K1_BOOT := $(SOURCES)/coreboot/src/soc/spacemit/k1/boot
K1_LOADER := $(BUILD)/sram/loader.bin
K1_IMAGE := $(ROOT)/tools/k1/image.py
K1_RVA23_BUILD := $(BUILD)/opensbi-rva23
K1_RVA23_FIRMWARE := $(K1_RVA23_BUILD)/platform/generic/firmware/fw_dynamic.elf
K1_TRAINING_SOURCE ?=

.PHONY: k1-loader opensbi-rva23
k1-loader:
	$(PYTHON) "$(ROOT)/tools/k1/training.py" --output "$(BUILD)/sram/k1_training.h" \
	  $(if $(K1_TRAINING_SOURCE),--source "$(K1_TRAINING_SOURCE)")
	$(MAKE) -C "$(K1_BOOT)" CROSS_COMPILE="$(CROSS_COMPILE)" OUT="$(BUILD)/sram"

opensbi-rva23:
	mkdir -p "$(K1_RVA23_BUILD)"
	$(MAKE) -C "$(SOURCES)/opensbi" O="$(K1_RVA23_BUILD)" PLATFORM=generic \
	  PLATFORM_DEFCONFIG="defconfig k1_rva23.config" CROSS_COMPILE="$(CROSS_COMPILE)" \
	  PLATFORM_RISCV_ISA="$(RISCV_ISA)" FW_TEXT_START=$(SBI_ADDRESS) FW_OPTIONS=$(SBI_FW_OPTIONS) -j$(JOBS)

normal: k1-loader opensbi-rva23 edk2-normal dtb coreboot-normal
	$(call assemble_rom,normal,)
	"$(BUILD)/coreboot-normal/cbfstool" "$(BUILD)/normal.rom" add-payload \
	  -n fallback/opensbi-rva23 -c lzma -f "$(K1_RVA23_FIRMWARE)"
	$(PYTHON) "$(K1_IMAGE)" pack --media emmc --rom "$(BUILD)/normal.rom" \
	  --sram "$(K1_LOADER)" --output "$(BUILD)/normal-boot0.bin"
	"$(PYTHON)" "$(K1_IMAGE)" pack --media spi --rom "$(BUILD)/normal.rom" \
	  --sram "$(K1_LOADER)" --output "$(BUILD)/normal-spi.bin"

recovery: normal
	$(PYTHON) "$(K1_IMAGE)" pack --media sd --rom "$(BUILD)/normal.rom" \
	  --sram "$(K1_LOADER)" --output "$(BUILD)/recovery-sd.img"
