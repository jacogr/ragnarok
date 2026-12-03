# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Strict minifuzz provisioning/framing refuses altered sources, incomplete frames and unsafe archive paths."""
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from setup_jam_minifuzz import source_files, retain_source, PINS
from jam_minifuzz_replay import receive, send
from jam_minifuzz_trace import write_trace


class FragmentedPeer:
    """Test transport returns bounded partial reads, independently of a real socket's chunking."""

    def __init__(self, data):
        self.data = bytearray(data)
        self.sent = b''

    def recv(self, size):
        result = bytes(self.data[:min(size, 2)])
        del self.data[:len(result)]
        return result

    def sendall(self, data):
        self.sent += data


class MinifuzzBoundaries(unittest.TestCase):
    """Test exact pinned-source ownership, safe extraction and complete bounded frame observations."""

    def test_current_assurance_schema(self):
        """Real pinned codecs accept current Tiny/Fuzz/Full records and refuse truncated or anchored records."""
        from setup_jam_minifuzz import prepare
        _, environment = prepare()
        environment['PYTHONPATH'] = str(Path(__file__).parent)+os.pathsep+environment['PYTHONPATH']
        code = '''
import json
import jam_types.fuzzer
from jam_types import ScaleBytes, spec
from scalecodec.base import RuntimeConfiguration
from scalecodec.exceptions import RemainingScaleBytesNotEmptyException
results = []
for profile, mask_bytes, validator in [('tiny', 1, 5), ('fuzz', 11, 254), ('full', 43, 1022)]:
    # Independent literal fields exercise geometry changes in the pristine current codec.
    spec.set_spec(profile)
    wire = b'\\x01'+bytes(mask_bytes-1)+validator.to_bytes(2, 'little')+b'Z'*64
    current = RuntimeConfiguration().create_scale_object('AvailAssurance', data=ScaleBytes(wire))
    value = current.decode()
    assert set(value) == {'bitfield', 'validator_index', 'signature'}
    assert value['validator_index'] == validator
    encoded = RuntimeConfiguration().create_scale_object('AvailAssurance').encode(value)
    assert bytes(encoded.data) == wire
    for malformed in [wire[:size] for size in range(len(wire))]+[bytes(32)+wire, wire+b'\\0']:
        # Every short prefix and the obsolete anchor/suffix must fail the complete-record decoder.
        try:
            RuntimeConfiguration().create_scale_object('AvailAssurance', data=ScaleBytes(malformed)).decode()
        except RemainingScaleBytesNotEmptyException:
            pass
        else:
            raise AssertionError('Malformed assurance accepted')
    results.append([profile, len(wire), validator])
print(json.dumps(results))
'''
        result = subprocess.run([sys.executable, '-S', '-c', code], env=environment,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout), [['tiny', 67, 5], ['fuzz', 77, 254], ['full', 109, 1022]])

    def test_profile_geometry_and_wire_names(self):
        """Current codecs retain exact profile dimensions and reject incomplete records and the obsolete label."""
        from setup_jam_minifuzz import prepare
        _, environment = prepare()
        environment['PYTHONPATH'] = str(Path(__file__).parent)+os.pathsep+environment['PYTHONPATH']
        code = r'''
import json
import jam_types.fuzzer
from jam_types import ScaleBytes, spec
from scalecodec.base import RuntimeConfiguration
from test_codec import reference_encode as natural
codec = RuntimeConfiguration()
assert codec.create_scale_object('JamSpec',data=ScaleBytes(b'\x01')).decode() == 'fuzz'
assert bytes(codec.create_scale_object('JamSpec').encode('fuzz').data) == b'\x01'
try:
    spec.set_spec('large')
except ValueError:
    pass
else:
    raise AssertionError('Obsolete profile name accepted')
rows = []
for profile, validators, epoch, tickets in [('tiny',6,12,3),('fuzz',255,60,4),('full',1023,600,16)]:
    # Literal geometry checks complete current records without borrowing dimensions from the codec under test.
    spec.set_spec(profile)
    for name, count, item_size in [('EpochMarkValidatorsKeys',validators,64),('TicketsXt',tickets,785)]:
        wire = natural(count)+bytes(item_size*count)
        decoded = codec.create_scale_object(name,data=ScaleBytes(wire)).decode()
        assert len(decoded) == count
        assert bytes(codec.create_scale_object(name).encode(decoded).data) == wire
        for malformed in [wire[:-1], wire+b'\0']:
            # Complete-record decoding rejects truncation and trailers. Native admission owns count limits.
            try:
                codec.create_scale_object(name,data=ScaleBytes(malformed)).decode()
            except Exception:
                pass
            else:
                raise AssertionError('Malformed bounded vector accepted')
    mark = bytes(33*epoch)
    decoded = codec.create_scale_object('TicketsMark',data=ScaleBytes(mark)).decode()
    assert len(decoded) == epoch and bytes(codec.create_scale_object('TicketsMark').encode(decoded).data) == mark
    rows.append([profile,validators,epoch,tickets])
print(json.dumps(rows))
'''
        result = subprocess.run([sys.executable, '-S', '-c', code], env=environment,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(json.loads(result.stdout), [['tiny',6,12,3],['fuzz',255,60,4],['full',1023,600,16]])

    def test_upstream_runner_profile_boundary(self):
        """Fuzz types do not imply Fuzz CLI support in the unchanged upstream minifuzz runner."""
        from setup_jam_minifuzz import prepare
        script, environment = prepare()
        with tempfile.TemporaryDirectory() as folder:
            rejected = subprocess.run([sys.executable, '-S', str(script), '--spec', 'fuzz',
                                       '--trace-dir', folder], env=environment,
                                      capture_output=True, text=True, timeout=30)
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("invalid choice: 'fuzz'", rejected.stderr)

    def test_release_schema_isolation(self):
        """Each isolated process round-trips its release's records without changing historical assurances."""
        from setup_jam_minifuzz import prepare
        from state_accounts_oracle import wire as metadata
        from test_codec import reference_encode as natural
        with self.assertRaises(ValueError):
            prepare(schema='0.7.2')  # No fallback to a different release.
        values = (1, 128, 0, 2**32+7, 3, 9)
        current_activity = b''.join(map(natural, values))
        historical_values = (*values[:3], 2**32-1, *values[4:])
        historical_activity = b''.join(value.to_bytes(4, 'little') for value in historical_values)
        current_service = metadata((bytes(range(32)), (900, 17, 2, 3, 4, 5), (6, 7, 8, 9, 42, 11)))
        historical_service = current_service[:33] + current_service[41:49] + current_service[57:]
        code = '''
import json
import sys
import jam_types.fuzzer
from jam_types import ScaleBytes, spec
from scalecodec.base import RuntimeConfiguration

spec.set_spec('tiny')
codec = RuntimeConfiguration()
def round_trip(name, hex_bytes):
    wire = bytes.fromhex(hex_bytes)
    decoded = codec.create_scale_object(name, data=ScaleBytes(wire)).decode()
    assert bytes(codec.create_scale_object(name).encode(decoded).data) == wire
    return decoded

activity = round_trip('ValidatorActivityRecord', sys.argv[1])
service = round_trip('ServiceInfo', sys.argv[2])
assurance = round_trip('AvailAssurance', sys.argv[3])
print(json.dumps([activity, service, sorted(assurance)]))
'''
        assurance = b'\x01' + b'\x05\x00' + b'Z'*64
        for schema, activity, service, expected in (
                ('current', current_activity, current_service, values),
                ('0.8.0', historical_activity, historical_service, historical_values)):
            with self.subTest(schema=schema):
                _, environment = prepare(schema=schema)
                result = subprocess.run([sys.executable, '-S', '-c', code, activity.hex(), service.hex(),
                                         (assurance if schema == 'current' else b'A'*32 + assurance).hex()],
                                        env=environment, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
                record, account, fields = json.loads(result.stdout)
                self.assertEqual(tuple(record[key] for key in
                                       ('blocks', 'tickets', 'pre_images', 'pre_images_size',
                                        'guarantees', 'assurances')), expected)
                supervisor = {k: v for k, v in account.items() if k.startswith('supervisor')}
                self.assertEqual(supervisor, {'supervisor': 42, 'supervisor_creation_slot': 11,
                                              'supervisor_balance': 17} if schema == 'current' else {})
                self.assertEqual(fields, ['bitfield', 'signature', 'validator_index'] if schema == 'current'
                                 else ['anchor', 'bitfield', 'signature', 'validator_index'])

    def archive(self, name='source/value.py'):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr(name, b'value = 1\n')
        return buffer.getvalue()

    def test_source_archive_and_warm_tree(self):
        """A pristine warm source is reusable; modified or injected files cannot silently become upstream code."""
        data = self.archive()
        self.assertEqual(source_files(data, 'source'), {'value.py': b'value = 1\n'})
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/'source'
            retain_source(data, target, 'source')
            retain_source(data, target, 'source')
            (target/'value.py').write_bytes(b'value = 2\n')
            with self.assertRaises(ValueError): retain_source(data, target, 'source')
            (target/'value.py').write_bytes(b'value = 1\n')
            (target/'injected.py').write_bytes(b'')
            with self.assertRaises(ValueError): retain_source(data, target, 'source')
        for name in ('/source/a', 'source/../a', 'source/./a', 'source//a', 'other/a'):
            with self.assertRaises(ValueError): source_files(self.archive(name), 'source')

    def test_complete_bounded_frames(self):
        """Fragmentation preserves exact bytes; zero/oversized extents and every truncated suffix fail."""
        payload = b'\x02'+bytes(32)
        frame = struct.pack('<I', len(payload))+payload
        self.assertEqual(receive(FragmentedPeer(frame)), payload)
        for index in range(len(frame)):
            with self.assertRaises(ValueError): receive(FragmentedPeer(frame[:index]))
        for size in (0, 16777217, 2**32-1):
            with self.assertRaises(ValueError): receive(FragmentedPeer(struct.pack('<I', size)))
        peer = FragmentedPeer(b'')
        send(peer, payload)
        self.assertEqual(peer.sent, frame)

    def test_observed_import_outcome_extents_and_types(self):
        """Count actual root/refusal replies; malformed roots and other protocol errors cannot substitute for an import outcome."""
        from jam_minifuzz_replay import import_outcome
        from jam_minifuzz_trace import IMPORT_REJECTED
        self.assertEqual(import_outcome(b'\x03signed',b'\x02'+bytes(32)),(1,0))
        self.assertEqual(import_outcome(b'\x03signed',IMPORT_REJECTED),(0,1))
        self.assertEqual(import_outcome(b'\x04query',b'\x05state'),(0,0))
        for reply in (b'',b'\x02'+bytes(31),b'\x02'+bytes(33),b'\xffother',b'\x05state'):
            with self.assertRaises(ValueError): import_outcome(b'\x03signed',reply)

    def test_interrupted_stream_peer_close_order(self):
        """Either close order still requires EOF; unrelated shutdown failures and residual replies never pass."""
        import errno
        from unittest.mock import Mock
        from jam_fuzzer_stream_recovery import interrupted_eof
        peer = Mock();peer.recv.return_value = b''
        self.assertTrue(interrupted_eof(peer))
        peer.shutdown.side_effect = OSError(errno.ENOTCONN,'already closed')
        self.assertTrue(interrupted_eof(peer))
        peer.recv.return_value = b'\0'
        self.assertFalse(interrupted_eof(peer))
        peer.shutdown.side_effect = OSError(errno.EBADF,'invalid descriptor')
        with self.assertRaises(OSError): interrupted_eof(peer)
        peer.shutdown.side_effect = OSError(errno.ENOTCONN,'already closed')
        peer.recv.side_effect = ConnectionResetError('reset is not EOF')
        with self.assertRaises(ConnectionResetError): interrupted_eof(peer)

    def test_trace_pairs_are_exact_and_fresh(self):
        """A manifest binds every raw binary pair; stale or unrelated directory contents refuse replay."""
        pair = (b'\x04'+bytes(32), b'\x05\x00')
        with tempfile.TemporaryDirectory() as folder:
            files = write_trace(folder, [pair])
            self.assertEqual(len(files), 2)
            self.assertEqual((Path(folder)/'00000000_fuzzer_get_state.bin').read_bytes(), pair[0])
            with self.assertRaises(ValueError): write_trace(folder, [pair])

    def test_pure_dependency_pins(self):
        """No floating upstream ref, source installer or platform-native wheel enters the isolated codec path."""
        pins = json.loads(PINS.read_text())
        for entry in (*pins['sources'].values(), pins['historical_jam_types']):
            self.assertRegex(entry['commit'], r'^[0-9a-f]{40}$')
            self.assertIn(entry['commit'], entry['url'])
            self.assertRegex(entry['sha256'], r'^[0-9a-f]{64}$')
        for entry in pins['wheels'].values():
            self.assertTrue(entry['filename'].endswith('none-any.whl'))
            self.assertRegex(entry['sha256'], r'^[0-9a-f]{64}$')

    def test_original_last_finite_sibling_queries(self):
        """Nine variants leave seven retained variants after original-last occupies the eighth position."""
        from collections import Counter
        from state_layout_oracle import digest
        from jam_minifuzz_trace import exchanges, retained_sibling_queries
        state = bytes(32)+b'\0'
        steps = [dict(kind='V',header=b'variant'+bytes([index]),block=b'block'+bytes([index]),state=state) for index in range(9)]
        steps += [dict(kind='B',header=b'original',block=b'original-block',state=state),
                  dict(kind='B',header=b'child',block=b'child-block',state=state)]
        job = dict(header=b'seed',state=state,initialize=b'initialize',steps=steps,fork_capacity=8)
        self.assertEqual(retained_sibling_queries(job),7)
        queries = Counter(request[1:] for request,_ in exchanges(job) if request[:1] == b'\x04')
        for index,step in enumerate(steps[:9]):
            self.assertEqual(queries[digest(step['header'])],1 if index < 2 else 2)
        # A one-position window retains the original alone, with no accidental negative-zero slice.
        job['fork_capacity'] = 1
        self.assertEqual(retained_sibling_queries(job),0)
        queries = Counter(request[1:] for request,_ in exchanges(job) if request[:1] == b'\x04')
        self.assertTrue(all(queries[digest(step['header'])] == 1 for step in steps[:9]))
        for invalid in (0,65,True):
            job['fork_capacity'] = invalid
            with self.assertRaises(AssertionError): exchanges(job)
        job['fork_capacity'] = 8;job['steps'] = steps[:9]
        with self.assertRaises(AssertionError): exchanges(job)


class RefusedImportTrace(unittest.TestCase):
    """A signed refused import cannot change the selected header or prematurely retire a sibling group."""

    def test_exact_error_and_prior_map_after_refusal(self):
        """The imported candidate identity is never used to query a nonexistent posterior state."""
        from jam_minifuzz_trace import exchanges, IMPORT_REJECTED
        from state_layout_oracle import digest
        seed = b'seed';header = b'accepted';rejected = b'rejected'
        state = bytes(32)+b'seed-map';after = bytes([1])*32+b'posterior-map'
        job = dict(initialize=b'\x01init',header=seed,state=state,steps=[
            dict(kind='B',block=b'valid',header=header,state=after),
            dict(kind='R',block=b'bad',header=rejected,state=after)])
        pairs = exchanges(job)
        self.assertEqual(pairs[-3],(b'\x03bad',b'\xff\x14ImportBlock rejected'))
        self.assertEqual(pairs[-2],(b'\x04'+digest(header),b'\x05posterior-map'))
        self.assertEqual(IMPORT_REJECTED,b'\xff\x14ImportBlock rejected')
        with tempfile.TemporaryDirectory() as folder:
            files = write_trace(folder,pairs)
            self.assertTrue(any(name.endswith('_target_error.bin') for name in files))

    def test_refusal_does_not_retire_valid_siblings(self):
        """Only original-last publication retires variants; an intermediate Error keeps the exact sibling query budget."""
        from jam_minifuzz_trace import exchanges,retained_sibling_queries
        state = bytes(32)+b'map'
        steps = [dict(kind=kind,block=bytes([i]),header=bytes([i]),state=state)
                 for i,kind in enumerate(('V','R','B'))]
        job = dict(initialize=b'init',header=b'seed',state=state,steps=steps)
        self.assertEqual(retained_sibling_queries(job),1)
        self.assertEqual(len(exchanges(job)),11)
