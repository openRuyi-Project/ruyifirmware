# SPDX-License-Identifier: MIT
EDK_FD := $(EDK_WORK)/Build/$(EDK_PLATFORM)/$(TARGET)_GCC/FV/$(FD_FILE)
ifeq ($(BOARD),eic7700)
all verify package: edk2-normal
	for board in p550 megrez starpro64; do
	  $(MAKE) BOARD="$$board" BUILD="$(BUILD)/$$board" DIST="$(abspath $(DIST))/$$board/$(TARGET)" \
	    EIC7700_SHARED_BUILD="$(abspath $(BUILD))" $@
	done
else
DTB := $(BUILD)/$(DTB_FILE)
SBI_BUILD ?= $(BUILD)/opensbi
SBI_FIRMWARE := $(SBI_BUILD)/platform/generic/firmware/fw_dynamic.elf
COREBOOT_TARGETS := coreboot-normal
IMAGE_FILES := normal-spi.bin
VERIFY_INPUTS := --rom normal-spi.bin normal
ifeq ($(PACKAGE_BOARD),d560)
include $(ROOT)/platforms/d560/build.mk
else ifneq ($(filter sg2042 sg2044,$(PACKAGE_BOARD)),)
IMAGE_FILES := $(if $(SOPHGO_SPI_PACKER),normal-spi.bin) recovery-sd.img
include $(ROOT)/platforms/sophgo/common.mk
else
ifeq ($(RECOVERY_METHOD),jtag)
COREBOOT_TARGETS += coreboot-recovery
IMAGE_FILES += recovery-jtag.rom recovery-bootblock.bin $(FD_FILE) $(DTB_FILE)
VERIFY_INPUTS += --rom recovery-jtag.rom recovery --bootblock recovery-bootblock.bin
else ifeq ($(RECOVERY_METHOD),sd)
IMAGE_FILES := normal-boot0.bin normal-spi.bin recovery-sd.img
VERIFY_INPUTS := --rom normal-boot0.bin emmc --rom normal-spi.bin spi --rom recovery-sd.img sd \
  --k1 "$(K1_LOADER)" "$(SBI_FIRMWARE)" "$(K1_RVA23_FIRMWARE)"
else ifeq ($(RECOVERY_METHOD),bootrom)
IMAGE_FILES += recovery-bootrom.bin
VERIFY_INPUTS += --bootrom recovery-bootrom.bin
else ifeq ($(RECOVERY_METHOD),uart-jtag)
IMAGE_FILES += recovery-jtag.rom recovery-ddr.ihex
VERIFY_INPUTS += --rom recovery-jtag.rom recovery --uart recovery-ddr.ihex
else ifeq ($(RECOVERY_METHOD),usb-storage)
VERIFY_INPUTS += --usb-storage
else
$(error Unsupported RECOVERY_METHOD=$(RECOVERY_METHOD))
endif

.PHONY: multiarch prepare-inputs check-settings-abi
recovery: check-settings-abi

check-settings-abi:
	$(PYTHON) "$(ROOT)/scripts/check-settings-abi.py" "$(SOURCES)" --cross-compile "$(CROSS_COMPILE)" $(SETTINGS_ABI_ARGS)

prepare-inputs: check-settings-abi
	if [[ -n "$(INPUT_PREPARER)" ]]; then
	  $(PYTHON) "$(ROOT)/$(INPUT_PREPARER)" "$(SOURCES)" "$(BUILD)" $(INPUT_PREPARER_ARGS)
	fi

DTB_FILES ?= $(DTB_FILE)
DTB_TARGETS := $(addprefix $(BUILD)/,$(DTB_FILES))
# Single-board ports may use fixed values for both lookups.
dtb_args = --dtb "$(1)" "$(call CBFS_DTB_NAME,$(1))" "$(call DTB_COMPATIBLE,$(1))"

dtb: $(DTB_TARGETS)

.PHONY: $(DTB_TARGETS)
$(DTB_TARGETS): $(BUILD)/%.dtb: $(SOURCES)/linux/$(DTB_SOURCE)
	mkdir -p "$(@D)"
	gcc -E -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp -I"$(SOURCES)/linux/include" \
	  "$<" -o "$(@:.dtb=.dts)"
	dtc -I dts -O dtb -o "$@" "$(@:.dtb=.dts)"
	for node in $(FIRMWARE_IRQ_NODES); do
	  fdtput -t s "$@" "$$node" status okay
	done

# $(1): coreboot variant, $(2): DTB filename.
define add_dtb
	entry="$(call CBFS_DTB_NAME,$(2))"
	if [[ "$(CBFS_REPLACE_DTB)" == TRUE ]]; then
	  "$(BUILD)/coreboot-$(1)/cbfstool" "$(BUILD)/$(1).rom" remove -n "$$entry"
	fi
	"$(BUILD)/coreboot-$(1)/cbfstool" "$(BUILD)/$(1).rom" add -n "$$entry" -t raw -f "$(BUILD)/$(2)"
endef

# $(1): coreboot variant, $(2): output image.
define assemble_rom
	cp "$(BUILD)/coreboot-$(1)/coreboot.rom" "$(BUILD)/$(1).rom"
	$(foreach file,$(DTB_FILES),$(call add_dtb,$(1),$(file));)
	"$(BUILD)/coreboot-$(1)/cbfstool" "$(BUILD)/$(1).rom" add-flat-binary -n fallback/payload \
	  -f "$(EDK_FD)" -l $(PAYLOAD_ADDRESS) -e $(PAYLOAD_ADDRESS) -c lzma
	if [[ -n "$(ROM_PACKER)" ]]; then
	  $(PYTHON) "$(ROOT)/$(ROM_PACKER)" nor --rom "$(BUILD)/$(1).rom" \
	    $(ROM_PACK_ARGS) --output "$(BUILD)/$(2)"
	elif [[ -n "$(2)" ]]; then
	  cp "$(BUILD)/$(1).rom" "$(BUILD)/$(2)"
	fi
	if [[ -n "$(SETTINGS_TOOL)" ]]; then
	  $(PYTHON) "$(ROOT)/$(SETTINGS_TOOL)" "$(BUILD)/$(2)" \
	    --default-emulation $(if $(filter TRUE,$(EMULATION_DEFAULT)),enabled,disabled) --output "$(BUILD)/$(2)"
	fi
endef

ifneq ($(RECOVERY_METHOD),sd)
normal: prepare-inputs edk2-normal dtb coreboot-normal
	$(call assemble_rom,normal,normal-spi.bin)

ifeq ($(RECOVERY_METHOD),jtag)
recovery: edk2-normal dtb coreboot-recovery
	$(call assemble_rom,recovery,recovery-jtag.rom)
	cp "$(BUILD)/coreboot-recovery/cbfs/fallback/bootblock.raw.bin" "$(BUILD)/recovery-bootblock.bin"
	$(PYTHON) "$(ROOT)/scripts/recovery-layout.py" $(BOARD) --output "$(BUILD)/recovery-addresses.tcl" \
	  --rom "$(BUILD)/recovery-jtag.rom" --nm "$(COREBOOT_CROSS_COMPILE)nm" \
	  --bootblock "$(BUILD)/coreboot-recovery/cbfs/fallback/bootblock.debug"
else ifeq ($(RECOVERY_METHOD),bootrom)
recovery: normal
	$(PYTHON) "$(ROOT)/$(ROM_PACKER)" ram --rom "$(BUILD)/normal-spi.bin" --output "$(BUILD)/recovery-bootrom.bin"
else ifeq ($(RECOVERY_METHOD),usb-storage)
recovery: normal
else
recovery: normal
	cp "$(BUILD)/normal.rom" "$(BUILD)/recovery-jtag.rom"
	$(PYTHON) "$(ROOT)/$(ROM_PACKER)" uart $(ROM_RECOVERY_PACK_ARGS) --output "$(BUILD)/recovery-ddr.ihex"
	$(PYTHON) "$(ROOT)/scripts/recovery-layout.py" $(BOARD) --output "$(BUILD)/recovery-addresses.tcl" \
	  --rom "$(BUILD)/recovery-jtag.rom"
endif
endif

source-info:
	mkdir -p "$(BUILD)"
	for tree in coreboot opensbi edk2 edk2-ruyi linux edk2-platforms MultiArchUefiPkg unicorn; do
	  printf '%-18s ' "$$tree"
	  git -C "$(SOURCES)/$$tree" rev-parse HEAD
	done > "$(BUILD)/source-revisions.txt"
	git -C "$(ROOT)" submodule status --recursive > "$(BUILD)/submodules.txt"
	$(CROSS_COMPILE)gcc --version > "$(BUILD)/toolchain.txt"
	printf '%s\n' "BOARD=$(BOARD)" "TARGET=$(TARGET)" "COREBOOT_LOGLEVEL=$(COREBOOT_LOGLEVEL)" \
	  "OPENSBI_FW_OPTIONS=$(SBI_FW_OPTIONS)" "EDK2_DEBUG_PRINT_ERROR_LEVEL=$(DEBUG_PRINT_ERROR_LEVEL)" \
	  "PXE_BOOT_INCLUDED=TRUE" "HTTP_BOOT_INCLUDED=TRUE" "OPENSBI_RISCV_ISA=$(RISCV_ISA)" > "$(BUILD)/build-options.txt"
	$(record_build_options)
	if [[ -f "$(BUILD)/coreboot-normal.config" ]]; then
	  sed -n 's/^CONFIG_RISCV_ARCH=/COREBOOT_RISCV_ISA=/p' "$(BUILD)/coreboot-normal.config" >> "$(BUILD)/build-options.txt"
	fi

verify: all check-settings-abi
	$(PYTHON) "$(ROOT)/scripts/verify-images.py" "$(BUILD)" --images $(IMAGE_FILES) $(VERIFY_INPUTS) \
	  --fd "$(FD_FILE)" --fd-size $(FD_SIZE) --address $(PAYLOAD_ADDRESS) \
	  $(foreach file,$(DTB_FILES),$(call dtb_args,$(file))) \
	  --cbfstool "$(BUILD)/coreboot-normal/cbfstool"

endif

.PHONY: normal recovery dtb opensbi-normal $(COREBOOT_TARGETS) source-info

all: normal recovery source-info
	cd "$(BUILD)"
	sha256sum $(IMAGE_FILES) > SHA256SUMS

opensbi-normal:
	$(MAKE) -C "$(SOURCES)/opensbi" O="$(SBI_BUILD)" PLATFORM=generic \
	  CROSS_COMPILE="$(CROSS_COMPILE)" PLATFORM_RISCV_ISA="$(RISCV_ISA)" \
	  FW_TEXT_START=$(SBI_ADDRESS) FW_OPTIONS=$(SBI_FW_OPTIONS) -j$(JOBS)

$(COREBOOT_TARGETS): coreboot-%: opensbi-normal
	mkdir -p "$(BUILD)"
	sed '/^CONFIG_DEFAULT_CONSOLE_LOGLEVEL_[0-9]=/d' "$(SOURCES)/coreboot/configs/$(COREBOOT_CONFIG)" > "$(BUILD)/coreboot-$*.config"
	printf 'CONFIG_DEFAULT_CONSOLE_LOGLEVEL_%s=y\n' "$(COREBOOT_LOGLEVEL)" >> "$(BUILD)/coreboot-$*.config"
	printf '%s\n' 'CONFIG_OPENSBI_BLOB_PATH="fw_dynamic.elf"' >> "$(BUILD)/coreboot-$*.config"
	if [[ "$*" == recovery ]]; then
	  printf '%s\n' '$(COREBOOT_RECOVERY_OPTION)' >> "$(BUILD)/coreboot-$*.config"
	fi
	CROSS_COMPILE_riscv="$(COREBOOT_CROSS_COMPILE)" $(MAKE) -C "$(SOURCES)/coreboot" \
	  obj="$(BUILD)/coreboot-$*" DOTCONFIG="$(BUILD)/coreboot-$*.config" UPDATED_SUBMODULES=1 olddefconfig
	CROSS_COMPILE_riscv="$(COREBOOT_CROSS_COMPILE)" $(MAKE) -C "$(SOURCES)/coreboot" \
	  opensbi-source-y="$(SBI_FIRMWARE)" \
	  COMPILER_RT_bootblock= COMPILER_RT_romstage= COMPILER_RT_ramstage= \
	  obj="$(BUILD)/coreboot-$*" DOTCONFIG="$(BUILD)/coreboot-$*.config" UPDATED_SUBMODULES=1 -j$(JOBS)

package: verify
	$(PYTHON) "$(ROOT)/scripts/package.py" "$(BUILD)" "$(DIST)" $(PACKAGE_COMMON) $(PACKAGE_EXTRA)
endif

export FIRMWARE_VER

.PHONY: prepare-versions
prepare-versions:
	$(PYTHON) "$(ROOT)/scripts/firmware-components.py" --fetch "$(SOURCES)"

prepare:
	git -C "$(ROOT)" submodule sync --recursive
	git -C "$(ROOT)" submodule update --init --recursive --depth 1 --jobs $(JOBS)
	$(MAKE) prepare-versions

.PHONY: multiarch
EMULATION_DEFAULT := $(if $(filter TRUE,$(X64EMU_ENABLE)),$(EMULATION_ENABLE),FALSE)

define record_build_options
cat "$(EDK_WORK)/version.txt" >> "$(BUILD)/build-options.txt"
printf '%s\n' "X64EMU_ENABLE=$(X64EMU_ENABLE)" "EMULATION_ENABLE=$(EMULATION_DEFAULT)" >> "$(BUILD)/build-options.txt"
if [[ "$(X64EMU_ENABLE)" == TRUE ]]; then
  printf '%s\n' "MAU_SUPPORTS_AARCH64_BINS=YES" "EMULATOR_RISCV_ISA=$(RISCV_ISA)" >> "$(BUILD)/build-options.txt"
fi
endef

multiarch:
	$(MAKE) -C "$(SOURCES)/MultiArchUefiPkg" EDK2_DIR="$(SOURCES)/edk2" \
	  MAU_BUILD_DIR="$(BUILD)/multiarch" TARGET=$(TARGET) JOBS=$(JOBS) MAU_DYNAMIC_POLICY=TRUE \
	  MAU_SUPPORTS_AARCH64_BINS=YES MAU_RISCV_ISA="$(RISCV_ISA)" CROSS_COMPILE="$(CROSS_COMPILE)" PYTHON="$(PYTHON)"

ifneq ($(EIC7700_SHARED_BUILD),)
edk2-normal:
	mkdir -p "$(BUILD)"
else
# Generate once per invocation, including a standalone source-info run.
# Shared EIC7700 packages use the version from the parent UEFI build.
.PHONY: firmware-version
edk2-normal source-info: firmware-version
firmware-version:
	mkdir -p "$(EDK_WORK)"
	FIRMWARE_VER=$$($(PYTHON) "$(ROOT)/scripts/firmware-version.py")
	printf '%s\n' "FIRMWARE_VER=$$FIRMWARE_VER" > "$(EDK_WORK)/version.txt"
	$(PYTHON) "$(ROOT)/scripts/firmware-components.py" "$(SOURCES)" >> "$(EDK_WORK)/version.txt"

edk2-normal: $(if $(filter TRUE,$(X64EMU_ENABLE)),multiarch)
	mkdir -p "$(EDK_WORK)/Conf" "$(EDK_WORK)/X64EmulatorBin"
	if [[ "$(X64EMU_ENABLE)" == TRUE ]]; then
	  $(PYTHON) "$(SOURCES)/edk2-ruyi/tools/fetch-amd-gop.py" "$(EDK_WORK)/AmdGop"
	  cp "$(MAU_EFI)" "$(MAU_DEPEX)" "$(EDK_WORK)/X64EmulatorBin/"
	fi
	$(MAKE) -C "$(SOURCES)/edk2/BaseTools/Source/C" -j$(JOBS)
	export WORKSPACE="$(EDK_WORK)"
	export PACKAGES_PATH="$(EDK_WORK):$(SOURCES):$(SOURCES)/edk2-ruyi:$(SOURCES)/edk2-platforms:$(SOURCES)/edk2"
	export GCC_RISCV64_PREFIX="$(CROSS_COMPILE)" PYTHON_COMMAND="$(PYTHON)"
	export CONF_PATH="$(EDK_WORK)/Conf"
	unset EDK_TOOLS_PATH
	set +u
	source "$(SOURCES)/edk2/edksetup.sh"
	set -u
	FIRMWARE_VER=$$(sed -n 's/^FIRMWARE_VER=//p' "$(EDK_WORK)/version.txt")
	components=$$(sed -n 's/^FIRMWARE_COMPONENTS=//p' "$(EDK_WORK)/version.txt")
	release_date=$$($(PYTHON) "$(ROOT)/scripts/firmware-version.py" --release-date)
	date_args=()
	if [[ -n "$$release_date" ]]; then
	  date_args=(-D "FIRMWARE_RELEASE_DATE=$$release_date")
	fi
	build -a RISCV64 "$${date_args[@]}" -p "$(EDK_DSC)" -t GCC -b $(TARGET) -n $(JOBS) \
	  -D "FIRMWARE_VER=$$FIRMWARE_VER" -D "FIRMWARE_COMPONENTS=$$components" \
	  -D X64EMU_ENABLE=$(X64EMU_ENABLE) -D EMULATION_ENABLE=$(EMULATION_DEFAULT) \
	  -D DEBUG_PRINT_ERROR_LEVEL=$(DEBUG_PRINT_ERROR_LEVEL) $(EDK_EXTRA_FLAGS)
endif
	cp "$(EDK_FD)" "$(BUILD)/$(FD_FILE)"
ifeq ($(X64EMU_ENABLE),TRUE)
	cp "$(EDK_WORK)/AmdGop/amd-gop.json" "$(BUILD)/amd-gop.json"
else
	$(RM) "$(BUILD)/amd-gop.json"
endif

.PHONY: all verify package edk2-normal prepare help

help:
	printf '%s\n' 'make BOARD=<board> TARGET=RELEASE package' \
	  'Boards: $(filter-out eic7700 eic7702,$(BOARDS))' \
	  'BOARD=eic7700 packages P550, Megrez and StarPro64 with one UEFI build.' \
	  'BOARD=eic7702 packages D560.' \
	  'TARGET=DEBUG enables diagnostic logging.' \
	  'Builds: build/<board>/<target>; packages: dist/<board>/<target>' \
	  'PXE and HTTP boot are configured in UEFI Setup.' \
	  'X64EMU_ENABLE=FALSE omits the emulator and AMD GOP on any board.' \
	  'X64EMU_ENABLE=TRUE EMULATION_ENABLE=FALSE includes them with emulation initially off.' \
	  'See docs/<board>/INSTALL.txt for installation and recovery.'
