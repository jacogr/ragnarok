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
compiler,_=installed()
tools=NativeChecks(OUT)
receipts={}
if '--run-only' not in sys.argv:
    try:
        PATH.write_text(s)
        for driver in ('sieve','doom'):
            source=ROOT/'tests/performance'/('pvm_'+driver+'.nim')
            r,binary=tools.build(compiler,source,'census-'+driver,defines=(*native_defines(),'pvmArm64JitOwnerReceipt'),cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),environment=execution_environment(),timeout=360)
            receipts[driver]={k:v for k,v in r.items() if k!='output'}
            (OUT/'builds.json').write_text(json.dumps(receipts,indent=2))
            if r['exit_code']: raise RuntimeError(r['output'][-5000:])
        # Registered native witnesses exercise bridge families absent from the three real guests.
        from pvm_native_ci import architecture
        from native_requirements import NATIVE_REQUIREMENTS
        from native_tests import unit_source
        arch=architecture(__import__('platform').machine())
        suite='pvm_shared_async_'+('arm' if arch=='arm64' else 'x86')
        profile=NATIVE_REQUIREMENTS[suite]
        row,binary=tools.build(compiler,unit_source(suite),'census-witness',defines=profile['defines'],cflags=('-I'+str(ROOT/'native/pvm_jit'),),environment=execution_environment(),timeout=360)
        receipts['witness']={k:v for k,v in row.items() if k!='output'}
        (OUT/'builds.json').write_text(json.dumps(receipts,indent=2))
        if row['exit_code']:raise RuntimeError(row['output'][-5000:])
    finally:
        PATH.write_text(OLD)
# Run maintained full semantic checks; census instrumentation invalidates all clocks.
for case in ('pinky','sieve','tick'):
    if case=='tick':
        folder=fixtures/'doom'
        env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_DOOM_PHASE='tick',RAGNAROK_PVM_DOOM_PRICING='prepared',RAGNAROK_PVM_DOOM_PREPARATION='1',RAGNAROK_PVM_DOOM_TIMING='1',RAGNAROK_PVM_DOOM_ASSERT='0',RAGNAROK_PVM_LOCAL_ONECALL='0',RAGNAROK_PVM_DOOM_INPUT=folder,RAGNAROK_PVM_DOOM_LIFECYCLE='0',RAGNAROK_PVM_DOOM_ROM=folder/'doom1.wad')
        driver='doom';size=1;extra=[(folder/'tick.events').stat().st_size]
    else:
        size=10000000 if case=='sieve' else 1
        folder=fixtures/case
        env=execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',RAGNAROK_PVM_GUEST=case,RAGNAROK_PVM_PRICING='prepared',RAGNAROK_PVM_SIEVE_SAMPLES='13',RAGNAROK_PVM_SIEVE_CLOCK='1',RAGNAROK_PVM_SIEVE_INPUT=folder/f'input-{size}.bin',RAGNAROK_PVM_SIEVE_EXPECTED=folder/f'expected-{size}.bin')
        if case=='sieve':env['RAGNAROK_PVM_SIEVE_ARTIFACT']=str(ROOT/'tests/fixtures/pvm-sieve/sieve.polkavm')
        driver='sieve';extra=[]
    r=tools.command([OUT/('census-'+driver)],'census-'+case,environment=env,timeout=360)
    if r['exit_code']:raise RuntimeError(r['output'][-5000:])
    clean='\n'.join(line for line in r['output'].splitlines() if not line.startswith('HANDOFF-'))+'\n'
    parsed=parse_application(clean,'jit',case,size,*extra,require_full=True)
    assert parsed['policy']['actual']=='jit'
    (OUT/(case+'-semantic.json')).write_text(json.dumps(parsed,indent=2))
    print(case,'PASS',flush=True)

r=tools.command([OUT/'census-witness'],'census-witness-run',environment=execution_environment(),timeout=360)
if r['exit_code']:raise RuntimeError(r['output'][-5000:])
clean='\n'.join(line for line in r['output'].splitlines() if not line.startswith('HANDOFF-'))+'\n'
assert clean.strip()==unit_source(suite).with_suffix('.output').read_text().strip()
print('registered witnesses PASS',flush=True)
