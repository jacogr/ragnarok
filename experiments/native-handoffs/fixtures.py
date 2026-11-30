# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Disposable credited-native handoff census; all emitted timing values are discarded."""
from pathlib import Path
import sys,json,hashlib,gzip,shutil
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tools'))
from native_checks import NativeChecks
from setup_nimony import installed
from pvm_jit_platform import native_defines
from pvm_ci_performance import execution_environment,parse_application
OUT=ROOT/'build/handoffs'
OUT.mkdir(parents=True,exist_ok=True)
PATH=ROOT/'src/pvm/internal/handler_stream.nim'
OLD=PATH.read_text()
FAMILY='''
proc censusFamily(worker: FlatHandler): int =
  ## Identify every production bridge, including native ring charge identities.
  if worker == flatNativePure: return 1
  if worker == flatNativeLoop: return 2
  when NativeCheckedReadEnabled:
    if worker == flatNativeReadBody: return 3
    if worker == flatNativeReadContinuation: return 4
    if worker == flatChargedShape[200, 139, 82, true] or
        worker == flatChargedShape[131, -1, 88, true] or
        worker == flatChargedShape[151, 152, 173, true]: return 7
  when NativeReadCycleEnabled:
    if worker == flatNativeReadCycle: return 5
    if worker == flatNativeBitmap: return 6
    if worker == flatMixedLoopEntry: return 8
    if worker == flatFusionEntry: return 9
  0

'''
assert OLD.count('template flatDispatchLoop(')==1
s=OLD.replace('import std/[assertions, bitops]', 'import std/[assertions, bitops, syncio]')
s=s.replace('template flatDispatchLoop(',FAMILY+'template flatDispatchLoop(')
s=s.replace('  var node = entry\n  while node != flatStop:', '''  var node = entry
  var censusCalls = default(array[10, uint64])
  var censusDirect = default(array[10, array[10, uint64]])
  var censusCharged = default(array[10, array[10, uint64]])
  var censusDelayed = default(array[10, array[10, uint64]])
  var censusGaps = default(array[10, uint64])
  var censusLast = 0
  var censusGap = 0'u64
  var censusOperations = 0'u64
  while node != flatStop:''')
s=s.replace('    if selected == flatCharge:\n      # Preserve temporary', '''    let censusBefore = nativeOperationCount(f.nativeSession)
    var censusKind = censusFamily(selected)
    let censusCharge = selected == flatCharge
    if selected == flatCharge:
      # Preserve temporary''')
s=s.replace('          let body = f.handlers[int(node)]\n          node = if body == nil:', '''          let body = f.handlers[int(node)]
          censusKind = censusFamily(body)
          node = if body == nil:''')
s=s.replace('      node = selected(f, node)\n\nwhen NativeCheckedReadEnabled:', '''      node = selected(f, node)
    let censusAfter = nativeOperationCount(f.nativeSession)
    if censusAfter > censusBefore:
      inc censusCalls[censusKind]
      censusOperations += censusAfter-censusBefore
      if censusLast != 0:
        if censusGap != 0:
          inc censusDelayed[censusLast][censusKind]
          inc censusGaps[int(min(censusGap, 9'u64))]
        elif censusCharge:
          inc censusCharged[censusLast][censusKind]
        else:
          inc censusDirect[censusLast][censusKind]
      censusLast = censusKind
      censusGap = 0
    elif censusLast != 0:
      inc censusGap
  if censusOperations != 0:
    echo "HANDOFF-START,", censusOperations
    for source in 0..<10:
      if censusCalls[source] != 0: echo "HANDOFF-CALL,", source, ",", censusCalls[source]
      if censusGaps[source] != 0: echo "HANDOFF-GAP,", source, ",", censusGaps[source]
      for target in 0..<10:
        if censusDirect[source][target] != 0:
          echo "HANDOFF-DIRECT,", source, ",", target, ",", censusDirect[source][target]
        if censusCharged[source][target] != 0:
          echo "HANDOFF-CHARGED,", source, ",", target, ",", censusCharged[source][target]
        if censusDelayed[source][target] != 0:
          echo "HANDOFF-DELAYED,", source, ",", target, ",", censusDelayed[source][target]
    echo "HANDOFF-END"

when NativeCheckedReadEnabled:''')
assert s!=OLD and 'let censusAfter' in s
(OUT/'instrumented.nim').write_text(s)
HERE=Path(__file__).resolve().parent
fixtures=OUT/'fixtures'
for name, digest in json.loads((HERE/'fixture-hashes.json').read_text()).items():
    p=fixtures/name;p.parent.mkdir(parents=True,exist_ok=True)
    data=(ROOT/'vendor/polkavm/examples/doom/roms/doom1.wad').read_bytes() if name.endswith('.wad') else gzip.decompress((HERE/'fixtures'/(name+'.gz')).read_bytes())
    assert hashlib.sha256(data).hexdigest()==digest
    p.write_bytes(data)
print('fixtures PASS')
