# SPDX-License-Identifier: MIT
PACKAGE_COMMON :=

.PHONY: sophgo-boot-firmware
sophgo-boot-firmware:
	cd "$(ROOT)/platforms/$(PACKAGE_BOARD)" && sha256sum -c SHA256SUMS

SOPHGO_DTS_DIR := $(SOURCES)/linux/arch/riscv/boot/dts/sophgo
SOPHGO_DTB_FILES := $(addprefix $(BUILD)/,$(addsuffix .dtb,$(SOPHGO_DTBS)))

dtb: $(SOPHGO_DTB_FILES)

.PHONY: $(SOPHGO_DTB_FILES)
$(SOPHGO_DTB_FILES): $(BUILD)/%.dtb: $(SOPHGO_DTS_DIR)/%.dts
	mkdir -p "$(@D)"
	gcc -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
	  -I"$(SOURCES)/linux/include" -I"$(SOPHGO_DTS_DIR)" "$<" | \
	  dtc -I dts -O dtb -o "$@"

normal: sophgo-boot-firmware edk2-normal dtb coreboot-normal
	cd "$(BUILD)"
	work=$$(mktemp -d "$(BUILD)/.pack.XXXXXXXX")
	trap 'rm -rf "$$work"' EXIT
	rom="$$work/zsbl.bin"
	cp coreboot-normal/coreboot.rom "$$rom"
	for name in $(SOPHGO_DTBS); do
	  coreboot-normal/cbfstool "$$rom" add -n "$$name.dtb" -t raw -a 8 -f "$$name.dtb"
	done
ifneq ($(SOPHGO_EXPLICIT_BOARD_DTB),)
	coreboot-normal/cbfstool "$$rom" add -n board.dtb -t raw -a 8 -f "$(SOPHGO_EXPLICIT_BOARD_DTB)"
endif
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
ifneq ($(SOPHGO_EXPLICIT_BOARD_DTB),)
	mcopy "$(BUILD)/$(SOPHGO_EXPLICIT_BOARD_DTB)" p:/riscv64/board.dtb
endif
	mv recovery-sd.img "$(BUILD)/"

source-info: sophgo-boot-firmware
	mkdir -p "$(BUILD)"
	for tree in coreboot opensbi edk2 edk2-ruyi edk2-platforms linux MultiArchUefiPkg unicorn; do
	  printf '%-20s %s\n' "$$tree" "$$(git -C "$(SOURCES)/$$tree" rev-parse HEAD)"
	done > "$(BUILD)/source-revisions.txt"
	cat "$(ROOT)/platforms/$(PACKAGE_BOARD)/SHA256SUMS" >> "$(BUILD)/source-revisions.txt"
	git -C "$(ROOT)" submodule status --recursive > "$(BUILD)/submodules.txt"
	$(CROSS_COMPILE)gcc --version > "$(BUILD)/toolchain.txt"
	printf 'BOARD=%s\nTARGET=%s\nCOREBOOT_LOGLEVEL=%s\nOPENSBI_FW_OPTIONS=%s\n' \
	  "$(BOARD)" "$(TARGET)" "$(COREBOOT_LOGLEVEL)" "$(SBI_FW_OPTIONS)" > "$(BUILD)/build-options.txt"
	$(record_emulation_options)

verify: all
	$(PYTHON) "$(ROOT)/platforms/sophgo/verify.py" "$(BUILD)" "$(SOPHGO_BOOT_FIRMWARE)" "$(SBI_FIRMWARE)" --board $(PACKAGE_BOARD) $(SOPHGO_VERIFY_FLAGS)
