# SPDX-License-Identifier: MIT
PACKAGE_BOARD := sg2042
ifeq ($(origin DIST),file)
DIST := $(ROOT)/dist/$(BOARD)/$(TARGET)
endif
include $(ROOT)/platforms/sg2042.mk

SOPHGO_DTBS := sg2042-sophgo-pisces
SOPHGO_SD_DTBS := $(SOPHGO_DTBS)
SOPHGO_EXPLICIT_BOARD_DTB := sg2042-sophgo-pisces.dtb
SOPHGO_VERIFY_FLAGS := --pisces
