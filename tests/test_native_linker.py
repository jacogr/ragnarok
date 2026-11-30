# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Check shipped/native linker parity and closed historical/current profile receipt acceptance."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build
from native_checks import NativeChecks
from native_linker import native_linker_flags
import native_tests
import pvm_cold_profile
import pvm_current_guest_profile
import pvm_current_synthetic_profile
import pvm_x86_jit_profile
from pvm_performance_fixtures import REVISION
from test_pvm_cold_profile import cohort as cold_cohort
from test_pvm_current_guest_profile import cohort as guest_cohort
from test_pvm_current_synthetic_profile import synthetic_cohort
from test_pvm_canonical_doom_profile import cohort as doom_cohort


class NativeLinkerPolicy(unittest.TestCase):
    """The real command planners agree, while ARM/Darwin and archived evidence keep their contracts."""

    def test_shipping_native_and_hastur_commands_share_the_host_policy(self):
        """Exercise all three build consumers without launching a compiler or preparing foreign libraries."""
        for system, machine, separated in (('Linux', 'x86_64', True), ('Linux', 'AMD64', True),
                                            ('Linux', 'aarch64', False), ('Darwin', 'arm64', False)):
            # Use explicit host identities so this test runs identically on every developer platform.
            with self.subTest(system=system, machine=machine), TemporaryDirectory() as folder, patch(
                    'native_linker.platform.system', return_value=system), patch(
                    'native_linker.platform.machine', return_value=machine):
                root = Path(folder)
                compiler = root/'n art/nimony'
                compiler.parent.mkdir()
                compiler.with_name('hastur').touch()
                peer = build.build_command(compiler, root/'peer', root/'crypto.so',
                                           root/'bandersnatch.so', root/'quic.so')
                checks = NativeChecks(root)
                with patch.object(checks, 'command', side_effect=lambda argv, *_args, **_kwargs:
                                  dict(command=[str(part) for part in argv], exit_code=0, output='')):
                    receipt, _ = checks.build(compiler, root/'main.nim', 'native')
                unit = native_tests.unit_command(compiler, 'pvm_memory_reuse')
                unit_flags = [part.removeprefix('--forward:') for part in unit
                              if part.startswith('--forward:')]
                for command in (peer, receipt['command'], unit_flags):
                    # The policy is a default for actual consumers, rather than a benchmark-only option.
                    self.assertEqual(command.count('--passL:-fuse-ld=lld'), int(system == 'Linux'))
                    self.assertEqual(command.count('--passL:-Wl,-z,separate-code'), int(separated))
                flags = native_linker_flags()
                flags.clear()
                self.assertEqual('--passL:-Wl,-z,separate-code' in native_linker_flags(), separated)

    def test_old_and_current_sealed_recipes_remain_closed(self):
        """All canonical readers accept each documented policy and reject duplicate/foreign arguments."""
        plans = (
            (guest_cohort, 'guest', lambda value: pvm_current_guest_profile.canonical_guest_plan(
                value, REVISION, (100000, 10000000))),
            (cold_cohort, 'guest', lambda value: pvm_cold_profile.sieve_plan(value, REVISION)),
            (synthetic_cohort, 'synthetic', lambda value:
                pvm_current_synthetic_profile.canonical_synthetic_plan(value, REVISION)),
            (doom_cohort, 'doom', lambda value: pvm_x86_jit_profile.canonical_doom_plan(value, REVISION)),
        )
        with TemporaryDirectory() as folder:
            for index, (fixture, family, plan) in enumerate(plans):
                # Each independent fixture owns its real input/image bytes and complete observations.
                root = Path(folder)/str(index)
                root.mkdir()
                value = fixture(root)
                command = next(row for row in value['builds'] if row['family'] == family)['run']['command']
                original = deepcopy(command)
                plan(value)
                command.remove('--passL:-Wl,-z,separate-code')
                plan(value)
                for argument in ('--passL:-Wl,-z,separate-code', '--passC:-DNDEBUG'):
                    # Selecting a recognized policy must not turn exact recipe checks into subset checks.
                    command[:] = [*original[:-3], argument, *original[-3:]]
                    with self.subTest(family=family, reader=index, argument=argument):
                        with self.assertRaises(ValueError):
                            plan(value)
