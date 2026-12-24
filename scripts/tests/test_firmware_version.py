# SPDX-License-Identifier: MIT
"""Check firmware identity with local release tags and shallow CI checkouts."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class FirmwareVersionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.script = self.repo / 'scripts' / 'firmware-version.py'
        self.script.parent.mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / self.script.name, self.script)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(('GIT_', 'GITHUB_')) and k != 'FIRMWARE_VER'}
        self.git('init', '-q')
        self.git('config', 'user.name', 'Han Gao')
        self.git('config', 'user.email', 'gaohan@iscas.ac.cn')
        self.git('commit', '-qm', 'Initial build', '--allow-empty')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.repo, *args],
                                       env=self.env, text=True).strip()

    def version(self, **kwargs):
        return subprocess.check_output([sys.executable, self.script],
                                       env={**self.env, **kwargs}, text=True).strip()

    def check_version(self, release, **kwargs):
        actual = self.version(**kwargs)
        self.assertEqual(actual, f"RuyiFirmware {release} ({self.git('rev-parse', 'HEAD')[:12]})")
        self.assertLessEqual(len(('version-bootloader: ' + actual).encode('ascii')), 60)

    def test_only_exact_release_tags(self):
        self.git('tag', 'unrelated')
        self.check_version('dev')
        self.git('tag', '-a', '20261224', '-m', 'Release')
        self.check_version('20261224')
        self.git('commit', '-qm', 'Next build', '--allow-empty')
        self.check_version('dev')

    def test_revisions_and_fastboot_limit(self):
        for tag in ('20261224-1', '20261224.2', '20261224.123'):
            self.git('tag', tag)
            self.check_version(tag)

    def test_tag_workflow(self):
        commit = self.git('rev-parse', 'HEAD')
        env = dict(GITHUB_SHA=commit, GITHUB_REF_TYPE='tag', GITHUB_REF_NAME='20261224.1')
        self.check_version('20261224.1', **env)
        self.git('tag', '20261224.2')
        self.check_version('20261224.1', **env)
        env['GITHUB_SHA'] = '0' * 40
        self.check_version('20261224.2', **env)

    def test_smbios_release_date(self):
        def release_date():
            return subprocess.check_output([sys.executable, self.script, '--release-date'],
                                           env=self.env, text=True).strip()

        self.assertEqual(release_date(), '')
        self.git('tag', '20240229.2')
        self.assertEqual(release_date(), '02/29/2024')
        self.git('tag', '20260229')
        self.assertEqual(release_date(), '')

    def test_source_info_without_a_firmware_build(self):
        root = Path(__file__).resolve().parents[2]
        for name in ('Makefile', 'rules.mk', 'scripts/firmware-components.py',
                     'platforms/eic7700.mk', 'platforms/d560.mk', 'platforms/d560/build.mk'):
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, target)
        for name in ('coreboot', 'opensbi', 'edk2', 'edk2-ruyi', 'linux',
                     'edk2-platforms', 'MultiArchUefiPkg', 'unicorn'):
            (self.repo / 'src' / name).mkdir(parents=True)
        self.git('clone', '-q', '--local', '.', 'src/edk2')
        self.git('-C', 'src/edk2', 'tag', 'edk2-stable202611')
        self.git('clone', '-q', '--local', '.', 'src/coreboot')
        self.git('-C', 'src/coreboot', 'tag', '26.12')
        self.git('-C', 'src/coreboot', 'tag', '20261224')
        header = self.repo / 'src/opensbi/include/sbi/sbi_version.h'
        header.parent.mkdir(parents=True)
        header.write_text('#define OPENSBI_VERSION_MAJOR 1\n#define OPENSBI_VERSION_MINOR 9\n')
        options = self.repo / 'build/d560/RELEASE/build-options.txt'
        for version in ('', 'Local build'):
            subprocess.run(['make', '-s', 'BOARD=d560', 'CROSS_COMPILE=', 'source-info'],
                           cwd=self.repo, env={**self.env, 'FIRMWARE_VER': version}, check=True)
            lines = options.read_text().splitlines()
            self.assertIn('FIRMWARE_VER=' + (version or self.version()), lines)
            self.assertIn('EDK2_VERSION=EDK II stable202611', lines)
            self.assertIn('FIRMWARE_COMPONENTS=EDK2 202611 / coreboot 26.12 / OpenSBI 1.9', lines)

        self.git('-C', 'src/coreboot', 'tag', '-d', '26.12')
        coreboot = self.git('-C', 'src/coreboot', 'rev-parse', '--short=12', 'HEAD')
        header.write_text('#define OPENSBI_VERSION_MAJOR 1\n#define OPENSBI_VERSION_MINOR 10\n')
        components = self.script.with_name('firmware-components.py')
        lines = subprocess.check_output([sys.executable, components, self.repo / 'src'],
                                        env=self.env, text=True).splitlines()
        self.assertIn(f'FIRMWARE_COMPONENTS=EDK2 202611 / coreboot {coreboot} / OpenSBI 1.10', lines)

    def test_override(self):
        self.git('tag', '20261224')
        self.assertEqual(self.version(FIRMWARE_VER='Ruyi test'), 'Ruyi test')


if __name__ == '__main__':
    unittest.main()
