# Linux Graphics and Known Issues

Use the native Linux kernel driver for your installed GPU, such as `amdgpu` on
a Radeon RX 550. Leave the generic EFI framebuffer drivers `efifb`
(`CONFIG_FB_EFI`) and `efidrm` (`CONFIG_DRM_EFIDRM`) disabled in the Linux
kernel configuration. When building a live or installer image, include the
native GPU driver together with the kernel modules and firmware built for that
kernel.

## PCIe host bridge conflict with `sysfb`

On Linux 7.3.3 and 7.4-rc1, `sysfb` conflicts with PCIe host bridges on
SpacemiT K3 and HiFive Unmatched when the UEFI framebuffer sits inside a PCIe
host bridge MMIO window. `sysfb` reserves the `BOOTFB` region before the PCIe
host bridge claims its window. The bridge probe can then fail with `-ENOMEM`
(`error -12`):

```text
resource collision: ... conflicts with BOOTFB ...
```

PCIe devices behind the affected bridge are then unavailable in Linux. See the
[proposed upstream fix on lore.kernel.org][sysfb-fix].

### Workaround

Add this parameter to the Linux kernel command line:

```text
initcall_blacklist=sysfb_init
```

For a single boot in GRUB, press `e` on the boot entry. Append
`initcall_blacklist=sysfb_init` to the `linux` line and press `Ctrl-x` to boot.
To keep the setting across reboots, add the parameter to your distribution's
bootloader configuration (such as `/etc/default/grub`).

This parameter prevents Linux from registering the firmware framebuffer at
handoff. UEFI graphics remain available before Linux starts, while Linux
display output requires a native graphics driver.

[sysfb-fix]: https://lore.kernel.org/all/20261107-sysfb-dt-pci-efifb-v1-1-86d6c598671a@iscas.ac.cn/
