# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Guard native test discovery and the pinned checked profile; application assertions live in Nim.

Exposes NativeUnitHarness for unittest discovery; test methods exercise the stated contracts.
"""
from pathlib import Path
from contextlib import ExitStack
import fcntl
import json
import hashlib
import io
import subprocess
import sys
import unittest
from harness_fixtures import temporary_folder, native_libraries
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import native_tests
from native_fixture_contracts import validate_fixture_contracts
from native_tests import unit_plan


# Prevent empty suites, missing evidence and an accidental global/unchecked compiler from producing green tests.
class NativeUnitHarness(unittest.TestCase):
    # All ordinary suite identities and checked-in native files must be scheduled exactly once.
    def test_complete_native_inventory(self):
        self.assertEqual(len(set(native_tests.UNIT_SUITES)), len(native_tests.UNIT_SUITES))
        actual = set((ROOT/'tests/unit').rglob('*.nim'))
        expected = {native_tests.unit_source(name) for name in native_tests.UNIT_SUITES}
        self.assertEqual(actual, expected)
        for path in expected:
            # Every discovered positive suite owns an explicit output contract.
            self.assertTrue(path.with_suffix('.output').is_file(), str(path))

    def test_credit_profile_selection_and_rejection(self):
        # Only the x86 Linux plan schedules the separately profiled credit witness.
        from copy import deepcopy
        from native_requirements import CREDIT_WITNESS_FLAGS, CREDIT_WITNESS_SUITE, validate_requirements
        name = CREDIT_WITNESS_SUITE
        for system, machine, supported in (('Linux', 'x86_64', True), ('Linux', 'aarch64', False),
                                            ('Darwin', 'arm64', False)):
            with patch.object(native_tests.platform, 'system', return_value=system), \
                    patch.object(native_tests.platform, 'machine', return_value=machine):
                selected = {member for _, members, _ in native_tests.unit_batches() for member in members}
                self.assertEqual(name in selected, supported)
                if not supported:
                    with self.assertRaisesRegex(ValueError, 'requires native Linux x86-64'):
                        native_tests.unit_command(Path('/compiler'), name)
        original = native_tests.NATIVE_REQUIREMENTS
        self.assertEqual(set(original[name]['defines']), CREDIT_WITNESS_FLAGS)
        self.assertEqual(original['pvm_read_cycle_execution_x86']['defines'],
                         ['pvmX86Jit', 'pvmSharedAsyncWitness'])
        for flags in (CREDIT_WITNESS_FLAGS - {'pvmX86ReadCycleRoleRegisters'},
                      CREDIT_WITNESS_FLAGS | {'pvmArm64Jit'}):
            records = deepcopy(original)
            records[name]['defines'] = sorted(flags)
            with self.assertRaisesRegex(ValueError, 'Incomplete or conflicting'):
                validate_requirements(records)

    # Grouping preserves every suite once and never mixes linked/network profiles into codec discovery.
    def test_batch_inventory(self):
        batches = native_tests.unit_batches()
        names = [name for _, members, _ in batches for name in members]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(set(names), {name for name in native_tests.UNIT_SUITES if native_tests.supports_unit(name)})
        for name, members, target in batches:
            if target is None:
                # Pure directory discovery must not acquire a linked/resource-bearing suite.
                self.assertTrue(set(members).isdisjoint(native_tests.UNIT_LINKS))
            else:
                self.assertEqual(members, (target,))
                self.assertIn(target, native_tests.UNIT_LINKS)

    # Any supported shard count covers every discovered suite exactly once, without new registrations.
    def test_partition_inventory(self):
        for count in range(1, 17):
            # Separate coverage and serial-load checks catch gaps, duplicates and accidentally duplicated corpora.
            partitions = [native_tests.unit_partition((index, count)) for index in range(1, count+1)]
            names = [name for batches, _ in partitions for _, members, _ in batches for name in members]
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(set(names), {name for name in native_tests.UNIT_SUITES if native_tests.supports_unit(name)})
            self.assertEqual(sum(corpora for _, corpora in partitions), 1)
            self.assertEqual(sum(batch[0] == 'codec' for batches, _ in partitions for batch in batches), int(count == 1))
            lengths = [sum(target is not None for _, _, target in batches) for batches, _ in partitions]
            self.assertLessEqual(max(lengths)-min(lengths), 1)
        self.assertEqual(native_tests.unit_partition(), (native_tests.unit_tasks(), True))
        self.assertEqual(native_tests.unit_partition((1, 1)), native_tests.unit_partition())

    # A shared seed changes assignment without losing suites, duplicating batches or touching global RNG.
    def test_seeded_partition_inventory(self):
        import random
        state = random.getstate()
        for count in (1, 2, 6, 16):
            # Independent runners reconstruct the same whole plan from discovery and one retained seed.
            for seed in ('40080775112', '40080775113'):
                partitions = [native_tests.unit_partition((index, count), seed)
                              for index in range(1, count+1)]
                self.assertEqual(partitions, [native_tests.unit_partition((index, count), seed)
                                              for index in range(1, count+1)])
                batches = [batch for selected, _ in partitions for batch in selected]
                names = [name for _, members, _ in batches for name in members]
                self.assertEqual(len(names), len(set(names)))
                self.assertEqual(set(names), {name for name in native_tests.UNIT_SUITES if native_tests.supports_unit(name)})
                self.assertEqual(sum(corpora for _, corpora in partitions), 1)
                self.assertEqual(sum(batch[0] == 'codec' for batch in batches), int(count == 1))
                if count > 1:
                    # Every CI batch is one original source main; no aggregate codec deadline hides unfinished siblings.
                    for name, members, target in batches:
                        self.assertEqual(target, name)
                        if name.startswith('asan:'):
                            self.assertEqual(members, ())
                            self.assertIn(name[5:], native_tests.unit_dependency_weights())
                        else:
                            self.assertEqual(members, (name,))
                            self.assertIn(name, native_tests.unit_dependency_weights())
                sizes = [len(selected)+int(corpora) for selected, corpora in partitions]
                self.assertLessEqual(max(sizes)-min(sizes), 1)
        self.assertNotEqual(native_tests.unit_partition((1, 16), '40080775112'),
                            native_tests.unit_partition((1, 16), '40080775113'))
        owners = {next(index for index in range(1, 17)
                       if native_tests.unit_partition((index, 16), str(seed))[1])
                  for seed in range(6)}
        self.assertGreater(len(owners), 1)
        self.assertEqual(random.getstate(), state)
        for seed in ('', ' ', 123, True):
            # Invalid recorded metadata cannot select a successful unrelated partition.
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                native_tests.unit_partition((1, 16), seed)

    # Empty, unbounded or malformed shard declarations cannot silently turn into partial verification.
    def test_invalid_partitions(self):
        for shard in [(0, 12), (13, 12), (1, 17), (9, 8), (1, 0), (True, 12), (1,), '1/12']:
            # Report metadata is validated with the same bounds as the CLI.
            with self.subTest(shard=shard), self.assertRaises(ValueError):
                native_tests.unit_partition(shard)
        for value in ['0/12', '1/17', '13/12', '2/1', 'one/12', '1', '1/12/12']:
            # Invalid CLI notation must fail before libraries or native tools are prepared.
            with self.subTest(value=value), self.assertRaises(ValueError):
                native_tests.parse_unit_shard(value)
        self.assertEqual(native_tests.parse_unit_shard('2/8'), (2, 8))
        self.assertEqual(native_tests.parse_unit_shard('12/12'), (12, 12))

    # Worker limits affect only directory discovery; linked and networking cases stay serial.
    def test_bounded_codec_workers(self):
        with temporary_folder('hastur') as folder:
            for ci, expected in (('true', '4'), ('', '4')):
                # Both CI and local discovery use the maintainer-selected four-worker default.
                with patch.dict(native_tests.os.environ, {'CI': ci}):
                    with patch.dict(native_tests.os.environ) as environment:
                        environment.pop('COMPILE_CHECK_JOBS', None)
                        self.assertIn('--jobs:'+expected, native_tests.unit_command(folder/'nimony'))
            for jobs in ('1', '2', '3', '4'):
                # A serial override and bounded larger values must reach the pinned runner unchanged.
                with self.subTest(jobs=jobs), patch.dict(native_tests.os.environ, {'COMPILE_CHECK_JOBS': jobs}):
                    self.assertIn('--jobs:'+jobs, native_tests.unit_command(folder/'nimony'))
                    self.assertIn('--jobs:1', native_tests.unit_command(folder/'nimony', 'quic_io'))
            for invalid in ('0', '-1', 'auto', '5', 'two'):
                # Invalid limits cannot silently become an unbounded or empty test pool.
                with self.subTest(jobs=invalid), patch.dict(native_tests.os.environ, {'COMPILE_CHECK_JOBS': invalid}):
                    with self.assertRaisesRegex(ValueError, 'COMPILE_CHECK_JOBS'):
                        native_tests.unit_command(folder/'nimony')

    def test_serial_codec_adapter_excludes_credit_profile(self):
        # A one-worker directory command still follows the filtered source inventory.
        import native_codec
        credit = native_tests.CREDIT_WITNESS_SUITE
        with temporary_folder('hastur') as folder, \
                patch.dict(native_tests.os.environ, {'COMPILE_CHECK_JOBS': '1'}), \
                patch.object(native_tests.platform, 'system', return_value='Linux'), \
                patch.object(native_tests.platform, 'machine', return_value='x86_64'), \
                patch.object(native_tests, 'cache_directory', return_value=folder/'cache'):
            command = native_tests.unit_command(folder/'nimony')
            self.assertEqual(command[:2], [sys.executable, str(ROOT/'tools/native_codec.py')])
            self.assertIn('--jobs:1', command)
            with patch.object(native_codec.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, stdout='', stderr='')) as execute:
                self.assertEqual(native_codec.run_codec_batch(command[2:]), 0)
            mains = {call.args[0][-1] for call in execute.call_args_list}
            self.assertNotIn(str(native_tests.unit_source(credit)), mains)
            self.assertIn(str(native_tests.unit_source('pvm_read_cycle_execution_x86')), mains)
            self.assertEqual(mains, {str(native_tests.unit_source(name))
                                     for name in native_tests.unit_batches()[0][1]})
            profiled = native_tests.unit_command(folder/'nimony', credit, {})
            self.assertIn('--forward:-d:pvmX86ReadCycleCredits', profiled)
            self.assertEqual(profiled[-1], str(native_tests.unit_source(credit)))

    # Relative scheduling history must stay under build, isolated across relocated compiler installations.
    def test_runner_work_directory(self):
        with temporary_folder() as folder:
            with patch.object(native_tests, 'ROOT', folder):
                first = native_tests.unit_work_directory(folder/'one/nimony')
                second = native_tests.unit_work_directory(folder/'two/nimony')
            self.assertNotEqual(first, second)
            self.assertTrue(first.is_dir())
            self.assertTrue(second.is_dir())
            self.assertTrue(first.is_relative_to(folder/'build/tests/native'))

    # An absent archive runner cannot fall back to an unrelated executable on PATH.
    def test_missing_pinned_runner(self):
        with temporary_folder() as temporary:
            with self.assertRaises(FileNotFoundError):
                native_tests.unit_command(temporary/'nimony')

    # Hastur considers zero discovered tests successful; reject that misleading project-level result explicitly.
    def test_empty_discovery(self):
        with temporary_folder('hastur') as folder:
            empty = folder/'empty'
            empty.mkdir()
            with patch.object(native_tests, 'UNIT_ROOT', empty):
                with self.assertRaisesRegex(ValueError, 'empty'):
                    native_tests.unit_command(folder/'nimony')

    # Each migrated positive test needs its checked-in output expectation before any native tool runs.
    def test_missing_expected_output(self):
        with temporary_folder('hastur') as folder:
            (folder/'test_missing.nim').write_text('assert true\n')
            with patch.object(native_tests, 'UNIT_ROOT', folder):
                with self.assertRaisesRegex(FileNotFoundError, 'expected output'):
                    native_tests.unit_command(folder/'nimony')

    # Both supported hosts must retain ARC, Clang, checks and LTO while isolating native test processes.
    def test_checked_host_profiles(self):
        with temporary_folder('hastur') as folder:
            for system in ('Linux', 'Darwin'):
                # Compare semantic flags and resolved tool identity, not one platform's temporary path spelling.
                with self.subTest(system=system), patch.object(native_tests.platform, 'system', return_value=system):
                    args = native_tests.unit_command(folder/'nimony', 'natural')
                    self.assertEqual(Path(args[0]), (folder/'hastur').resolve())
                    self.assertIn('--bindir:'+str(folder.resolve()), args)
                    for flag in ('--mm:arc', '--cc:clang', '-d:release', '--opt:speed',
                                 '--boundchecks:on'):
                        # Every compiler invocation must receive the established checked build profile.
                        self.assertIn('--forward:'+flag, args)
                    self.assertEqual('--forward:--passL:-fuse-ld=lld' in args, system == 'Linux')
                    self.assertIn('--joined:off', args)
                    self.assertEqual(args[-1], str(native_tests.unit_source('natural')))

    # The quick plan discovers pure codecs once and links each state case with its explicit native profile.
    def test_unit_entrypoint(self):
        """Keep pure codecs free of foreign libraries on the native host and Linux x86 policy path."""
        for system in (None, 'Linux'):
            # The explicit x86 host exercises the layout option even on Darwin/ARM development machines.
            with self.subTest(system=system or 'native'), ExitStack() as context:
                if system is not None:
                    context.enter_context(patch.object(native_tests.platform, 'system', return_value=system))
                    context.enter_context(patch.object(native_tests.platform, 'machine', return_value='x86_64'))
                folder = context.enter_context(temporary_folder('hastur'))
                libraries = native_libraries(folder)
                commands = unit_plan(folder/'nimony', libraries)
                supported = [name for name in native_tests.UNIT_LINKS if native_tests.supports_unit(name)]
                self.assertEqual(len(commands), 1+len(supported))
                self.assertEqual(commands[0][0], sys.executable)
                self.assertIn(str(ROOT/'tools/native_codec.py'), commands[0])
                self.assertIn(str((folder/'hastur').resolve()), commands[0])
                self.assertEqual(commands[0][-1], str(native_tests.UNIT_ROOT))
                allowed = {'--forward:--passL:-flto=thin', '--forward:--passL:-fuse-ld=lld',
                           '--forward:--passL:-Wl,-z,separate-code'}
                links = {arg for arg in commands[0] if '--passL:' in arg}
                # Admit only exact checked-profile options; a foreign library with a similar name still fails.
                self.assertLessEqual(links, allowed)
                if system == 'Linux':
                    self.assertIn('--forward:--passL:-Wl,-z,separate-code', links)
                self.assertCountEqual([arguments[-1] for arguments in commands[1:]],
                                      [str(native_tests.unit_source(name)) for name in supported])

    # Omitting selection preserves complete batching and all existing ARC evidence checks.
    def test_complete_run_scope(self):
        with temporary_folder() as folder, patch.object(native_tests, 'unit_plan',
                return_value=[['hastur', 'codecs'], ['hastur', 'linked']]) as plan, patch.object(
                native_tests, 'unit_environment', return_value={}) as environment, patch.object(
                native_tests, 'unit_work_directory', return_value=folder), patch.object(
                native_tests.subprocess, 'run') as run, patch.object(
                native_tests, 'unit_evidence', return_value={'cycles': 1000}) as evidence, patch('sys.stdout', new_callable=io.StringIO):
            compiler = folder/'nimony'
            native_tests.run_units(compiler, {}, {})
            self.assertCountEqual([call.args[0] for call in run.call_args_list], [['hastur', 'codecs'], ['hastur', 'linked']])
            self.assertTrue(all(call.kwargs['check'] and call.kwargs['env'] == {}
                                for call in run.call_args_list))
            self.assertCountEqual([call.args[1] for call in evidence.call_args_list], native_tests.ARC_SUITES)

    # Selected execution uses real command/environment planning; only the native process is mocked.
    def test_selected_suite_scope(self):
        """A focused request launches one checked suite and writes its own log without preparing siblings."""
        with temporary_folder('hastur') as folder, patch.object(native_tests, 'ROOT', folder), patch.object(
                native_tests.subprocess, 'run') as run, patch.object(
                native_tests, 'unit_evidence', return_value={'cycles': 1000}), patch('sys.stdout', new_callable=io.StringIO):
            native_tests.run_units(folder/'nimony', {}, {}, 'bits')
            self.assertEqual(run.call_count, 1)
            arguments = run.call_args.args[0]
            self.assertEqual(arguments[-1], str(native_tests.unit_source('bits')))
            self.assertIn('--forward:--mm:arc', arguments)
            self.assertTrue(run.call_args.kwargs['check'])
            self.assertIn('RAGNAROK_TEST_EVIDENCE', run.call_args.kwargs['env'])
            self.assertTrue((folder/'build/tests/native/selected/bits.log').is_file())

    # Quiet output must preserve a failing child status and retain diagnostics beyond its excerpt.
    def test_selected_suite_failure(self):
        # A real output stream records all lines even though the agent sees only the last forty.
        def fail(arguments, **kwargs):
            kwargs['stdout'].write(''.join('diagnostic-'+str(index)+'\n' for index in range(60)))
            raise subprocess.CalledProcessError(7, arguments)
        with temporary_folder('hastur') as folder, patch.object(native_tests, 'ROOT', folder), patch.object(
                native_tests.subprocess, 'run', side_effect=fail), patch('sys.stdout', new_callable=io.StringIO) as output:
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                native_tests.run_units(folder/'nimony', {}, {}, 'natural')
            self.assertEqual(raised.exception.returncode, 7)
            self.assertIn('diagnostic-59', output.getvalue())
            self.assertNotIn('diagnostic-0\n', output.getvalue())
            self.assertNotIn('PASS natural', output.getvalue())
            self.assertEqual(len((folder/'build/tests/native/selected/natural.log').read_text().splitlines()), 60)

    # Pure selected suites bypass unrelated native and integration preparation entirely.
    def test_selected_pure_entrypoint(self):
        with patch.object(sys, 'argv', ['native_tests.py', '--suite', 'natural']), patch(
                'setup_nimony.installed', return_value=(Path('/fixture/nimony'), None)), patch.object(
                native_tests, 'run_units') as run, patch('native_preparation.prepare_libraries') as prepare:
            native_tests.main()
            run.assert_called_once_with(Path('/fixture/nimony'), {}, {}, 'natural')
            prepare.assert_not_called()

    # Linked selection prepares only its declared libraries and never invokes aggregate fixtures or CE setup.
    def test_selected_linked_entrypoint(self):
        with temporary_folder() as folder, patch.object(native_tests, 'ROOT', folder), patch.object(
                sys, 'argv', ['native_tests.py', '--suite', 'state_layout']), patch(
                'setup_nimony.installed', return_value=(Path('/fixture/nimony'), None)), patch.object(
                native_tests, 'run_units') as run, patch('native_preparation.prepare_libraries',
                return_value=({'observer': 'library'}, None, {})) as libraries, patch(
                'native_preparation.prepare_integration') as integration, patch(
                'native_preparation.prepare_unit_fixtures') as fixtures, patch(
                'native_preparation.prepare_selected_fixture') as selected:
            native_tests.main()
            self.assertEqual(libraries.call_args.kwargs, {'required': ['observer']})
            run.assert_called_once_with(Path('/fixture/nimony'), {'observer': 'library'}, {}, 'state_layout')
            for unused in (integration, fixtures, selected):
                # A linked but unprepared suite must not generate any unrelated fixture.
                unused.assert_not_called()

    # Generated PVM fixtures need their provider even though their native library list is empty.
    def test_selected_prepared_entrypoint(self):
        with temporary_folder() as folder, patch.object(native_tests, 'ROOT', folder), patch.object(
                sys, 'argv', ['native_tests.py', '--suite', 'pvm_gas']), patch(
                'setup_nimony.installed', return_value=(Path('/fixture/nimony'), None)), patch.object(
                native_tests, 'run_units') as run, patch('native_preparation.prepare_libraries',
                return_value=({}, None, {})) as libraries, patch('native_preparation.prepare_selected_fixture',
                return_value=({'pvm_gas': 'fresh'}, {})) as selected, patch(
                'native_preparation.prepare_unit_fixtures') as aggregate:
            native_tests.main()
            self.assertEqual(libraries.call_args.kwargs, {'required': []})
            self.assertEqual(selected.call_args.args[:3], (folder/'build/tests/native/preparation', 'pvm_gas', None))
            run.assert_called_once_with(Path('/fixture/nimony'), {}, {'pvm_gas': 'fresh'}, 'pvm_gas')
            aggregate.assert_not_called()

    # Full discovery preserves aggregate preparation and records both PVM fixture stages before execution.
    def test_complete_entrypoint_evidence(self):
        def libraries(folder, record):
            # Full runs retain the original provider signature and their immediate evidence callback.
            record('crypto_native', {'crypto': True})
            return {'crypto': 'library'}, 'certs', {}
        def fixtures(folder, certificates, wires, reload, record):
            # These previously omitted names must not raise KeyError in the standalone launcher.
            record('pvm_step_fixture', {'step': True})
            record('pvm_gas_fixture', {'gas': True})
            return {'pvm_step': 'step', 'pvm_gas': 'gas'}, {}
        with temporary_folder() as folder, patch.object(native_tests, 'ROOT', folder), patch.object(
                sys, 'argv', ['native_tests.py']), patch('setup_nimony.installed',
                return_value=(Path('/fixture/nimony'), None)), patch.object(native_tests, 'run_units') as run, patch(
                'native_preparation.prepare_libraries', side_effect=libraries), patch(
                'native_preparation.prepare_integration', return_value=('wires', 'reload', {})) as integration, patch(
                'native_preparation.prepare_unit_fixtures', side_effect=fixtures), patch(
                'native_preparation.prepare_selected_fixture') as selected:
            native_tests.main()
            integration.assert_called_once_with(folder/'build/tests/native/preparation')
            run.assert_called_once_with(Path('/fixture/nimony'), {'crypto': 'library'},
                {'pvm_step': 'step', 'pvm_gas': 'gas'}, None)
            selected.assert_not_called()
            evidence = folder/'build/tests/native/preparation'
            self.assertEqual(json.loads((evidence/'pvm-step-preparation.json').read_text()), {'step': True})
            self.assertEqual(json.loads((evidence/'pvm-gas-preparation.json').read_text()), {'gas': True})

    # Misspellings must fail before provisioning rather than silently selecting every test.
    def test_unknown_selected_suite(self):
        with patch.object(sys, 'argv', ['native_tests.py', '--suite', 'no-such-suite']), patch(
                'setup_nimony.installed') as installed, patch('sys.stderr', new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as raised:
                native_tests.main()
            self.assertEqual(raised.exception.code, 2)
            installed.assert_not_called()

    # Missing linked profiles must fail before a stale native executable can satisfy a positive test.
    def test_linked_library_required(self):
        with temporary_folder('hastur') as folder:
            for libraries in (None, {}, {'crypto': folder/'missing'}):
                # A production-only map cannot satisfy a suite requiring refusal observation.
                with self.subTest(libraries=libraries), self.assertRaisesRegex(ValueError, 'profile: observer'):
                    native_tests.unit_command(folder/'nimony', 'state_layout', libraries)
            with self.assertRaisesRegex(FileNotFoundError, 'native unit library'):
                native_tests.unit_command(folder/'nimony', 'state_trie', {'crypto': folder/'missing'})

    # Forced SDK-first redirection appears only in explicitly declared OS observer profiles.
    def test_storage_io_redirect_isolation(self):
        with temporary_folder('hastur') as folder:
            libraries=native_libraries(folder)
            instrumented=native_tests.unit_command(folder/'nimony','storage_sync_failures',libraries)
            ordinary=native_tests.unit_command(folder/'nimony','storage_file_repository',libraries)
        self.assertIn('--forward:--passC:-include'+str(ROOT/'native/storage_io/redirect.h'),instrumented)
        self.assertIn('--forward:--passC:-DRAGNAROK_STORAGE_IO_FSYNC',instrumented)
        self.assertFalse(any('STORAGE_IO' in arg or 'storage_io/redirect.h' in arg for arg in ordinary))

    # Host-specific linker flags and profile caches must keep production and instrumented builds separate.
    def test_linked_host_profiles(self):
        with temporary_folder('hastur') as folder:
            libraries = native_libraries(folder)
            for system in ('Linux', 'Darwin'):
                # No native build occurs here; compare the planned Linux and local linking profiles explicitly.
                with patch.object(native_tests.platform, 'system', return_value=system), \
                        patch.object(native_tests.platform, 'machine', return_value='x86_64'):
                    caches = {}
                    for name, profile in native_tests.UNIT_LINKS.items():
                        if not native_tests.supports_unit(name):
                            continue
                        # Each case must get exactly its selected ABI, preserving observer isolation from production roots.
                        args = native_tests.unit_command(folder/'nimony', name, libraries)
                        if profile is not None:
                            # Native-free socket/disabled-provider cases must not acquire an accidental crypto dependency.
                            self.assertIn('--forward:--passL:'+str(libraries[profile].resolve()), args)
                            # Combined service suites intentionally select observed primitives and QUIC together.
                            selected = native_tests.NATIVE_REQUIREMENTS[name]
                            for library, path in libraries.items():
                                self.assertEqual('--forward:--passL:'+str(path.resolve()) in args,
                                                 library in selected['libraries'])

                        # Header-only JIT profiles also declare includes without selecting a library.
                        selected = native_tests.NATIVE_REQUIREMENTS[name]
                        self.assertEqual({arg for arg in args if arg.startswith('--forward:--passC:-I')},
                                         {'--forward:--passC:-I'+str(ROOT/'native'/include)
                                          for include in selected['includes']})
                        self.assertEqual('--forward:-d:integration' in args, name == 'quic_integration')
                        if name in ('validator_state', 'ticket_admission', 'ticket_state'):
                            # Rotation combines real ring primitives with independent setup/commit/hash refusal observers.
                            for key in ('bandersnatch', 'bandersnatch_observer'):
                                self.assertIn('--forward:--passL:'+str(libraries[key].resolve()), args)
                            for function in ('setup_new', 'setup_free', 'ring_verify' if name in ('ticket_admission', 'ticket_state') else 'commit'):
                                self.assertIn('--forward:--passC:-Dbs_'+function+'=bo_'+function, args)
                        if name == 'bandersnatch_owners':
                            # Both real and observed Rust ABIs plus exact call-site defines are required.
                            self.assertIn('--forward:--passL:'+str(libraries['bandersnatch_observer'].resolve()), args)
                            for function in ('key_new', 'key_free', 'setup_new', 'setup_free'):
                                self.assertIn('--forward:--passC:-Dbs_'+function+'=bo_'+function, args)
                        self.assertNotIn('--forward:--passC:-flto', args)
                        self.assertNotIn('--forward:--passL:-flto', args)
                        self.assertNotIn('--forward:--passC:-flto=thin', args)
                        self.assertNotIn('--forward:--passL:-flto=thin', args)
                        self.assertEqual('--forward:--passL:-fuse-ld=lld' in args, system == 'Linux')
                        record = native_tests.NATIVE_REQUIREMENTS[name]
                        key = json.dumps({field: record[field] for field in
                                          ('directory', 'defines', 'includes', 'libraries', 'observers')},
                                         sort_keys=True)
                        cache = next(arg for arg in args if arg.startswith('--cachedir:'))
                        self.assertEqual(caches.setdefault(key, cache), cache)
                    self.assertEqual(len(set(caches.values())), len(caches))
                    self.assertLess(len(caches), len(native_tests.UNIT_LINKS))

    # Sharing is restricted to identical ordered profiles and the same compiler installation.
    def test_compatible_serial_cache_reuse(self):
        with temporary_folder('hastur') as folder:
            libraries = native_libraries(folder)
            first = native_tests.unit_command(folder/'nimony', 'accumulation_assign_publication', libraries)
            second = native_tests.unit_command(folder/'nimony', 'accumulation_complete_batch', libraries)
            cache = lambda args: next(arg for arg in args if arg.startswith('--cachedir:'))
            self.assertEqual(cache(first), cache(second))
            self.assertNotEqual(first[-1], second[-1])
            self.assertIn('--joined:off', second)
            self.assertIn('--jobs:1', second)
            self.assertNotEqual(cache(first), cache(native_tests.unit_command(folder/'nimony')))
            other = folder/'other'
            other.mkdir()
            (other/'hastur').touch()
            self.assertNotEqual(cache(first), cache(native_tests.unit_command(
                other/'nimony', 'accumulation_assign_publication', libraries)))

    # Exceptional exits release the cache lock; another process must not acquire it during a run.
    def test_cache_lock_lifetime(self):
        with temporary_folder() as folder, patch.object(native_tests, 'ROOT', folder):
            compiler = folder/'bin/nimony'
            path = native_tests.cache_directory(compiler, folder/'build/tests/native', 'unit').parent/'run.lock'
            with self.assertRaisesRegex(RuntimeError, 'fixture failure'):
                with native_tests.unit_cache_lock(compiler):
                    # A separately opened descriptor observes the same inter-process exclusion.
                    with path.open('a') as other:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    raise RuntimeError('fixture failure')
            with path.open('a') as other:
                # The failure path must leave the next standalone/cumulative run able to proceed.
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(other, fcntl.LOCK_UN)

    # A native rebuild or changed header cannot reuse an executable built against previous bytes.
    def test_profile_cache_native_input_invalidation(self):
        with temporary_folder('hastur') as folder:
            libraries = native_libraries(folder)
            header = folder/'native/crypto/bridge.h'
            header.parent.mkdir(parents=True)
            header.write_text('first header')
            with patch.object(native_tests, 'ROOT', folder):
                cache = lambda: next(arg for arg in native_tests.unit_command(
                    folder/'nimony', 'accumulation_complete_batch', libraries)
                    if arg.startswith('--cachedir:'))
                first = cache()
                libraries['observer'].write_bytes(b'changed native library')
                second = cache()
                self.assertNotEqual(first, second)
                header.write_text('changed header')
                self.assertNotEqual(second, cache())

    # A moved linked source needs its own golden; the pure directory's expectations cannot cover it.
    def test_linked_expected_output_required(self):
        with temporary_folder('hastur') as folder:
            (folder/'test_state_trie.nim').write_text('assert true\n')
            with patch.dict(native_tests.UNIT_SOURCES, {'state_trie': folder/'test_state_trie.nim'}):
                with self.assertRaisesRegex(FileNotFoundError, 'expected output'):
                    native_tests.unit_command(folder/'nimony', 'state_trie', {'crypto': folder/'library'})

    # A codec batch in a shard neither requires another partition's fixtures nor clears its observations.
    def test_batch_environment_scope(self):
        with temporary_folder() as folder, patch.object(native_tests, 'unit_evidence_directory', return_value=folder):
            sibling = folder/'accumulation_context.json'
            sibling.write_text('sibling observation')
            environment = native_tests.unit_environment(Path('/fixture/nimony'), base={}, suites=('natural',))
            self.assertEqual(environment, {'RAGNAROK_TEST_EVIDENCE': str(folder)})
            self.assertEqual(sibling.read_text(), 'sibling observation')
            with self.assertRaisesRegex(ValueError, 'environment scope'):
                native_tests.unit_environment(Path('/fixture/nimony'), 'natural', suites=('bits',))
            with self.assertRaisesRegex(ValueError, 'environment scope'):
                native_tests.unit_environment(Path('/fixture/nimony'), suites=('natural', 'natural'))

    # Generated certificates/CE inputs must be explicitly prepared; inherited variables alone cannot satisfy them.
    def test_runtime_fixture_required(self):
        with temporary_folder() as temporary:
            with patch.object(native_tests, 'unit_evidence_directory', return_value=temporary):
                for name in ('application_block_download', 'application_download_loop', 'application_download_peers', 'application_download_session', 'application_download_startup', 'pvm_step', 'pvm_gas', 'quic_transport', 'quic_integration', 'state_store_replay', 'authorization_transition', 'history_transition', 'signing_domains', 'entropy_transition', 'validator_rotation', 'validator_state', 'ticket_admission', 'ticket_state',
                             'sealer_schedule', 'sealer_state', 'safrole_markers', 'marker_state',
                             'safrole_authentication', 'safrole_auth_state', 'safrole_transition',
                             'extrinsic_commitment', 'block_admission', 'disputes_transition',
                             'availability_transition', 'guarantor_assignments'):
                    # An old environment path is insufficient without a newly supplied required-file manifest.
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'prepared native unit fixtures'):
                        native_tests.unit_environment(Path('/fixture/nimony'), name, {'RAGNAROK_TEST_CERT': '/old'})

    # A changed later CE child must fail even when every earlier input and all paths remain valid.
    def test_runtime_fixture_integrity(self):
        with temporary_folder() as folder:
            for name in ('a.cert.pem', 'a.key.pem', 'a.pub', 'b.cert.pem', 'b.key.pem', 'b.pub'):
                # Certificate contents are irrelevant for manifest-only tooling checks.
                (folder/name).write_bytes(b'fixture')
            original, reload = folder/'original', folder/'reload'
            for target in (original, reload):
                target.mkdir()
                for index in range(8):
                    # Every listed sibling is required, not just the first usable child.
                    (target/(str(index)+'.bin')).write_bytes(bytes([index]))
            fixtures = native_tests.unit_runtime_fixtures(folder, original, reload)
            with patch.object(native_tests, 'unit_evidence_directory', return_value=folder/'evidence'):
                environment = native_tests.unit_environment(Path('/fixture/nimony'), 'quic_integration', fixtures=fixtures)
                self.assertEqual(environment['RAGNAROK_TEST_WIRES'], str(original))
                (reload/'7.bin').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    native_tests.unit_environment(Path('/fixture/nimony'), 'quic_integration', fixtures=fixtures)

    # Fresh runs must remove their own old observation while preserving unrelated completed suite data.
    def test_fresh_arc_observations(self):
        with temporary_folder() as folder:
            owner = folder/'ownership.json'
            report = folder/'report_snapshots.json'
            owner.write_text('{}')
            report.write_text('{}')
            with patch.object(native_tests, 'unit_evidence_directory', return_value=folder):
                environment = native_tests.unit_environment(Path('/fixture/nimony'), 'ownership', {'KEPT': 'yes'})
                self.assertFalse(owner.exists())
                self.assertTrue(report.exists())
                self.assertEqual(environment['RAGNAROK_TEST_EVIDENCE'], str(folder))
                self.assertEqual(environment['KEPT'], 'yes')
                native_tests.unit_environment(Path('/fixture/nimony'), 'report_snapshots')
                self.assertFalse(report.exists())

    # A successful native verdict cannot substitute missing, partial or malformed numeric evidence.
    def test_arc_observation_validation(self):
        valid = dict(cycles=1000, occupied_before=192, occupied_after=192, schemas=5)
        invalid = [[], {}, {**valid, 'cycles': 999}, {**valid, 'occupied_after': 193},
                   {**valid, 'occupied_before': '192'}, {**valid, 'schemas': 4},
                   {**valid, 'occupied_before': True}, {**valid, 'extra': 0}]
        with temporary_folder() as folder:
            with patch.object(native_tests, 'unit_evidence_directory', return_value=folder):
                for observed in invalid:
                    # Reject every malformed alternative, including booleans that Python otherwise treats as integers.
                    with self.subTest(observed=observed):
                        (folder/'ownership.json').write_text(json.dumps(observed))
                        with self.assertRaises(ValueError):
                            native_tests.unit_evidence(Path('/fixture/nimony'), 'ownership')
                (folder/'ownership.json').write_text(json.dumps(valid))
                self.assertEqual(native_tests.unit_evidence(Path('/fixture/nimony'), 'ownership'), valid)
                report = {key: value for key, value in valid.items() if key != 'schemas'}
                (folder/'report_snapshots.json').write_text(json.dumps(report))
                self.assertEqual(native_tests.unit_evidence(Path('/fixture/nimony'), 'report_snapshots'), report)

    # A file removed before execution must be produced again; a previous green run is not evidence.
    def test_missing_arc_observation(self):
        with temporary_folder() as temporary:
            with patch.object(native_tests, 'unit_evidence_directory', return_value=temporary):
                with self.assertRaises(FileNotFoundError):
                    native_tests.unit_evidence(Path('/fixture/nimony'), 'ownership')

    # The committed report snapshot must equal the pre-existing independent oracle, not production output.
    def test_guarantee_fixture_reference(self):
        from guarantees_oracle import record
        variable, path, required = native_tests.unit_static_fixtures('guarantees')[0]
        self.assertEqual(len(required), 1)
        self.assertEqual(required[0][0], path)
        expected = required[0][1]
        self.assertEqual(path.read_bytes(), record(0)['report'])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
        self.assertEqual(variable, 'RAGNAROK_GUARANTEE_FIXTURE')

    # Missing/changed fixtures cannot be replaced by an inherited environment path or stale build artifact.
    def test_guarantee_fixture_rejection(self):
        with temporary_folder() as folder:
            path = folder/'fixture.bin'
            fixture = ('RAGNAROK_GUARANTEE_FIXTURE', path, ((path, hashlib.sha256(b'fixture').hexdigest()),))
            with patch.dict(native_tests.FIXTURE_CONTRACTS, {'guarantee_report': fixture}, clear=True), patch.object(
                    native_tests, 'unit_evidence_directory', return_value=folder/'evidence'):
                with self.assertRaises(FileNotFoundError):
                    native_tests.unit_environment(Path('/fixture/nimony'), 'guarantees')
                path.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    validate_fixture_contracts(tuple(native_tests.FIXTURE_CONTRACTS))
                path.write_bytes(b'fixture')
                environment = native_tests.unit_environment(Path('/fixture/nimony'), 'guarantees',
                    {'RAGNAROK_GUARANTEE_FIXTURE': '/stale/fixture'})
                self.assertEqual(environment['RAGNAROK_GUARANTEE_FIXTURE'], str(path))

    # Every saved tiny child must match the original independently authored canonical input.
    def test_block_fixture_reference(self):
        from block_oracle import published
        variable, target, required = native_tests.unit_static_fixtures('block')[0]
        expected = dict(zip(('tickets', 'preimages', 'guarantees', 'assurances', 'disputes'),
                            published('tiny', 'E', canonical=True)))
        expected['header'] = published('tiny', 'B', canonical=True)[0]
        self.assertEqual(len(required), 6)
        for path, digest in required:
            # Compare source bytes as well as hashes so the fixture cannot be refreshed from the production encoder.
            with self.subTest(name=path.name):
                self.assertEqual(path.parent, target)
                self.assertEqual(path.read_bytes(), expected[path.stem])
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
        self.assertEqual(variable, 'RAGNAROK_BLOCK_FIXTURES')
        sources = {path for path, _ in required} | {native_tests.unit_static_fixtures('guarantees')[0][1]}
        self.assertTrue(sources <= set(native_tests.unit_fixture_sources()))

    # State report consumers must retain the same independently authored byte fixture and checksum.
    def test_state_report_reference(self):
        from state_availability_oracle import record
        _, report, _ = native_tests.unit_static_fixtures('state_availability')[0]
        self.assertEqual(report.read_bytes(), record(0)['report'])
        for case in ('state_availability', 'state_availability_private', 'state_workqueues', 'state_workqueues_private'):
            # Each public/private consumer must validate its exact input before native execution.
            variable, target, required = native_tests.unit_static_fixtures(case)[0]
            self.assertEqual(variable, 'RAGNAROK_STATE_REPORT')
            self.assertEqual(target, report)
            self.assertEqual(required, ((target, hashlib.sha256(target.read_bytes()).hexdigest()),))

    # The whole-state ownership fixture must remain independent of the production chapter codecs.
    def test_composition_fixture_reference(self):
        from state_composition_oracle import chapters
        expected = '\n'.join(raw.hex() for raw in chapters())+'\n'
        _, target, _ = native_tests.unit_static_fixtures('state_composition_private')[0]
        self.assertEqual(target.read_text(), expected)

    # One valid sibling cannot mask a missing or changed later fixture in the same directory.
    def test_block_fixture_group_rejection(self):
        with temporary_folder() as folder:
            first, last = folder/'first.bin', folder/'last.bin'
            first.write_bytes(b'first')
            required = ((first, hashlib.sha256(b'first').hexdigest()),
                        (last, hashlib.sha256(b'last').hexdigest()))
            fixture = ('RAGNAROK_BLOCK_FIXTURES', folder, required)
            with patch.dict(native_tests.FIXTURE_CONTRACTS, {'block_tiny': fixture}, clear=True), patch.object(
                    native_tests, 'unit_evidence_directory', return_value=folder/'evidence'):
                with self.assertRaises(FileNotFoundError):
                    native_tests.unit_environment(Path('/fixture/nimony'), 'block')
                last.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    validate_fixture_contracts(tuple(native_tests.FIXTURE_CONTRACTS))
                last.write_bytes(b'last')
                environment = native_tests.unit_environment(Path('/fixture/nimony'), 'block',
                    {'RAGNAROK_BLOCK_FIXTURES': '/stale/directory'})
                self.assertEqual(environment['RAGNAROK_BLOCK_FIXTURES'], str(folder))


# This Python suite tests launcher safety only; native application tests run through Hastur.
if __name__ == '__main__':
    unittest.main()
