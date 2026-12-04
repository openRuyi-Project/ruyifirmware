# Shared firmware build options

`X64EMU_ENABLE` is a public build option for every board. Set its default
to `TRUE` in the shared build configuration. Board and SoC makefiles
must inherit this default. Only an explicit `X64EMU_ENABLE=FALSE`
omits the driver emulator and AMD GOP from the firmware.

`EMULATION_ENABLE` controls the initial runtime setting. Setting it to
`FALSE` alone keeps the emulator in the image and available in Setup.
