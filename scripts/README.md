# Release tags

Use `tag-release.py` to create the same annotated tag in Ruyi Firmware and
each openRuyi component. The script tags the commits recorded in Ruyi
Firmware's current `HEAD`, including components with no new commits.
Linux keeps its existing tag. The upstream TianoCore `edk2-platforms`
repository is skipped.

Keep the component development repositories beside `ruyifirmware`, with
the names used in `.gitmodules`. Use `--repos-dir` for another directory.
The script does not tag the validation checkouts under `src/`.

Commit the release changes and submodule updates. Preview the targets:

```sh
python3 scripts/tag-release.py 20261108 --dry-run
```

Create the local tags:

```sh
python3 scripts/tag-release.py 20261108
```

The script checks every target before creating tags. It reuses a local
tag at the required commit and rejects a local tag at a different commit.
Use a new name, such as `20261108-1`, if a release tag already points to
another commit.

Run the printed push commands in order. Stop if any push fails.
A command also pushes `ruyi`
when that branch points to the tagged commit. The script never pushes or
replaces a tag. Git rejects conflicting remote tags when you push.
Push the Ruyi Firmware tag only after all component pushes succeed.
This starts the build and prerelease workflow.

## Firmware version

Firmware Setup, SMBIOS Type 0 and Fastboot `getvar version-bootloader`
use the same RuyiFirmware version. The value in parentheses contains
the first 12 hexadecimal digits of the main repository commit ID.

| Build | Display example |
| --- | --- |
| Release tag on the current commit | `RuyiFirmware 20261224 (0f4f5f0cf7b3)` |
| No release tag on the current commit | `RuyiFirmware dev (7d6da3a119a0)` |

Use release tags in the form `YYYYMMDD`, optionally followed by a dot or
hyphen and up to three digits. A tag build in GitHub Actions uses the
triggering tag. Local builds select the highest version-sorted release
tag on the current commit. An earlier release tag does not carry over.

SMBIOS Type 0 uses the calendar date in the release tag. If the tag is
absent or has an invalid date, SMBIOS uses the UTC date of the EDK II
build.

Setup shows the component versions directly below the firmware version.
For example, the fourth line can display
`EDK2 202611 / coreboot 26.12 / OpenSBI 1.9`.

The package records the firmware version as `FIRMWARE_VER` and the
component versions as `FIRMWARE_COMPONENTS` in `build-options.txt`.
It also records the EDK II base as `EDK2_VERSION`.

Run `make prepare` to fetch the EDK II and coreboot release tags.
If either checkout has no matching tag, the build uses its commit ID.
The build reads the OpenSBI version from `include/sbi/sbi_version.h`.

Set `FIRMWARE_VER` to override only the firmware version. The component
versions stay the same. For example, run
`make BOARD=p550 FIRMWARE_VER="Ruyi test" package`. Use up to 40 printable
ASCII characters to fit the Fastboot `getvar all` response.
