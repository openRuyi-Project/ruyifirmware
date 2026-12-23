# PINE64 StarPro64

This package targets the **PINE64 StarPro64** (ESWIN EIC7700X with 16 GiB or 32
GiB of LPDDR5). The board carries a 16 MiB SPI NOR chip, and the firmware image
occupies only the first 8 MiB. Normal updates leave the factory data records at
`0xf80000` and `0xfc0000` untouched.

- **DIP switches, flashing, and JTAG guide:** [INSTALL.txt](INSTALL.txt)
- **Settings, ECC, and image pre-configuration:** [Platform defaults](../settings.md)
- **Linux graphics and kernel notes:** [Linux issues](../linux-issues.md)
