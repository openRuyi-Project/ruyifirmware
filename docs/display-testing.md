# MS2130 Capture Card Sample Results

Two MS2130 HDMI-to-USB capture cards gave different results during UEFI display
testing. Both units report USB VID:PID `345f:2130`.

| Reported USB product string | Recorded result |
| --- | --- |
| `UltraSemi USB3 Video` | No pass |
| `MACROSILICON USB3.0 UHD` | Pass |

The `MACROSILICON USB3.0 UHD` card passed on 2026-11-13 with a HiFive Unmatched
and a Radeon RX 550 Baffin (`1002:67ff`). Video capture stayed active
throughout the boot test.

Results can change with a capture card's internal firmware. These two samples
did not have their internal firmware versions recorded, so another unit with
the same USB ID or product string may behave differently.
