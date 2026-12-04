# SPDX-License-Identifier: MIT
X64EMU_ENABLE := $(EMULATION_ENABLE)
PACKAGE_COMMON := $(if $(filter TRUE,$(X64EMU_ENABLE)),"$(EDK_WORK)/AmdGop/amd-gop.json") --board-docs-only

.PHONY: sophgo-boot-firmware
sophgo-boot-firmware:
	cd "$(ROOT)/platforms/$(BOARD)" && sha256sum -c SHA256SUMS

dtb:
	mkdir -p "$(BUILD)"
	for name in $(SOPHGO_DTBS); do
	  gcc -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp -I"$(SOURCES)/linux/include" \
	    -I"$(SOURCES)/linux/arch/riscv/boot/dts/sophgo" \
	    "$(if $(SOPHGO_BOARD_DTS),$(SOPHGO_BOARD_DTS),$(SOURCES)/linux/arch/riscv/boot/dts/sophgo/$$name.dts)" | dtc -I dts -O dtb -o "$(BUILD)/$$name.dtb"
	done

normal: sophgo-boot-firmware edk2-normal dtb coreboot-normal
	cd "$(BUILD)"
	work=$$(mktemp -d "$(BUILD)/.pack.XXXXXXXX")
	trap 'rm -rf "$$work"' EXIT
	rom="$$work/zsbl.bin"
	cp coreboot-normal/coreboot.rom "$$rom"
	for name in $(SOPHGO_DTBS); do
	  coreboot-normal/cbfstool "$$rom" add -n "$$name.dtb" -t raw -a 8 -f "$$name.dtb"
	done
	coreboot-normal/cbfstool "$$rom" add-flat-binary -n fallback/payload -c lzma \
	  -f "$(FD_FILE)" -l $(PAYLOAD_ADDRESS) -e $(PAYLOAD_ADDRESS)
ifneq ($(SOPHGO_COMPAT_SBI),)
	coreboot-normal/cbfstool "$$rom" add-payload -n fallback/opensbi-rva23 -c lzma -f "$(SOPHGO_COMPAT_SBI)"
endif
ifneq ($(SOPHGO_SPI_PACKER),)
	$(PYTHON) "$(ROOT)/$(SOPHGO_SPI_PACKER)" "$(SOPHGO_BOOT_FIRMWARE)" \
	  "$$rom" "$$work/normal-spi.bin"
	mv "$$work/normal-spi.bin" .
endif
	mv "$$rom" .

recovery: normal
	cd "$(BUILD)"
	work=$$(mktemp -d "$(BUILD)/.pack.XXXXXXXX")
	trap 'rm -rf "$$work"' EXIT
	cd "$$work"
	truncate -s 64M recovery-sd.img
	export MTOOLSRC="$$work/mtoolsrc"
	printf '%s\n' 'drive p: file="recovery-sd.img" partition=1' > "$$MTOOLSRC"
	mpartition -I -c -s 32 -h 64 -T 0x0c -b 2048 -a p:
	mformat -F -c 1 -v BOOTFIRM p:
	mmd p:/riscv64
	mcopy "$(SOPHGO_BOOT_FIRMWARE)" "$(BUILD)/zsbl.bin" "p:/$(SOPHGO_SD_DIRECTORY)"
ifneq ($(SOPHGO_SD_DTBS),)
	for name in $(SOPHGO_SD_DTBS); do
	  mcopy "$(BUILD)/$$name.dtb" p:/riscv64/
	done
endif
	mv recovery-sd.img "$(BUILD)/"

source-info: sophgo-boot-firmware
	mkdir -p "$(BUILD)"
	for tree in coreboot opensbi edk2 edk2-ruyi edk2-platforms linux MultiArchUefiPkg unicorn; do
	  printf '%-20s %s\n' "$$tree" "$$(git -C "$(SOURCES)/$$tree" rev-parse HEAD)"
	done > "$(BUILD)/source-revisions.txt"
	cat "$(ROOT)/platforms/$(BOARD)/SHA256SUMS" >> "$(BUILD)/source-revisions.txt"
	git -C "$(ROOT)" submodule status --recursive > "$(BUILD)/submodules.txt"
	$(CROSS_COMPILE)gcc --version > "$(BUILD)/toolchain.txt"
	printf 'BOARD=%s\nTARGET=%s\nX64EMU_ENABLE=%s\nCOREBOOT_LOGLEVEL=%s\nOPENSBI_FW_OPTIONS=%s\n' \
	  "$(BOARD)" "$(TARGET)" "$(X64EMU_ENABLE)" "$(COREBOOT_LOGLEVEL)" "$(SBI_FW_OPTIONS)" > "$(BUILD)/build-options.txt"

verify: all
	$(PYTHON) "$(ROOT)/platforms/sophgo/verify.py" "$(BUILD)" "$(SOPHGO_BOOT_FIRMWARE)" "$(SBI_FIRMWARE)" --board $(BOARD)
