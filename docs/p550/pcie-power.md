# Troubleshooting PCIe Power on HiFive Premier P550

Insufficient or unstable power can prevent a PCIe card from completing link
training on the HiFive Premier P550. A link training failure alone does not
identify a power fault.

Start with basic hardware checks:

1. Check card seating and any auxiliary 6-pin or 8-pin PCIe power connections.
2. Use an ATX or DC power supply rated for the board and all attached devices
   under peak load.
3. Cross-test with a known-working power supply and PCIe card to isolate the
   fault.

For electrical diagnosis, measure the slot's **12 V** and **3.3 V** rails on an
oscilloscope during startup. Confirm that `PERST#` transitions cleanly from low
to high after both rails stabilize. Keep the firmware build and attached
peripherals identical when comparing measurements.
