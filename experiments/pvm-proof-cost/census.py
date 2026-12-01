# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Capture final-call exact receipt keys in a disposable image; its clocks have no authority."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT/'tools'))
from native_checks import NativeChecks
from setup_nimony import installed
from pvm_jit_platform import native_defines
from pvm_ci_performance import execution_environment, parse_application

OUT = ROOT/'build/proof-cost'
OUT.mkdir(parents=True, exist_ok=True)
names = ('src/pvm/internal/native_fusion.nim', 'tests/performance/pvm_sieve.nim')
original = {name:(ROOT/name).read_bytes() for name in names}


def edit(name, before, after):
    """Require one exact source match, then restore every touched byte after compilation."""
    p = ROOT/name
    s = p.read_text()
    assert s.count(before) == 1, (name, before)
    p.write_text(s.replace(before, after))


def instrument():
    """Add only diagnostic TLS/printing, outside the unchanged native call ABI."""
    module = names[0]
    edit(module, 'import ./[dynamic_jump_cache', 'import std/syncio\nimport ./[dynamic_jump_cache')
    edit(module, 'func nativeFusionSlot*', '''var traceReceiptCensus {.threadvar.}: bool

proc receiptCensus*(enabled: bool) =
  ## Enable copied receipt-key output only for the selected diagnostic caller thread.
  traceReceiptCensus = enabled

func nativeFusionSlot*''')
    edit(module, '  # Borrow the fixed cache slot;', '''  if traceReceiptCensus:
    let a = if lastWord == 0: tail else: state.path[0]
    let b = if lastWord < 1: 0'u64 elif lastWord == 1: tail else: state.path[1]
    let c = if lastWord < 2: 0'u64 elif lastWord == 2: tail else: state.path[2]
    let d = if lastWord < 3: 0'u64 elif lastWord == 3: tail else: state.path[3]
    let e = if lastWord < 4: 0'u64 elif lastWord == 4: tail else: state.path[4]
    let f = if lastWord < 5: 0'u64 elif lastWord == 5: tail else: state.path[5]
    let g = if lastWord < 6: 0'u64 elif lastWord == 6: tail else: state.path[6]
    echo "RECEIPT,", index, ",", entry, ",", next, ",", state.visits, ",", state.paid,
      ",", gas-state.gas, ",", quota-state.remaining, ",", a, ",", b, ",", c,
      ",", d, ",", e, ",", f, ",", g, ",", (if lastWord < 7: 0'u64 else: tail)
  # Borrow the fixed cache slot;''')
    edit(module, '    return candidate.receipt', '    if traceReceiptCensus: echo "RECEIPT-HIT,0"\n    return candidate.receipt')
    edit(module, '    return other.receipt', '    if traceReceiptCensus: echo "RECEIPT-HIT,1"\n    return other.receipt')
    edit(module, '  result = nativeFusionExit(blocks, entry, next, gas, quota, state)',
         '  if traceReceiptCensus: echo "RECEIPT-MISS"\n  result = nativeFusionExit(blocks, entry, next, gas, quota, state)')
    edit(names[1], 'import ./pvm_invocation_scope',
         'import ../../src/pvm/internal/native_fusion as receipt_census\nimport ./pvm_invocation_scope')
    edit(names[1], 'for sample in 0..<samples:',
         'for sample in 0..<samples:\n  receipt_census.receiptCensus(sample == 12)')


compiler, _ = installed()
checks = NativeChecks(OUT)
if '--run-only' not in sys.argv:
    try:
        instrument()
        (OUT/'instrumentation.patch').write_bytes(subprocess.check_output(['git', 'diff', '--full-index', '--', *names]))
        source = ROOT/names[1]
        row, binary = checks.build(compiler, source, 'receipt-census',
            defines=(*native_defines(), 'pvmArm64JitOwnerReceipt'),
            cflags=('-I'+str(source.parent), '-I'+str(ROOT/'native/pvm_jit')),
            environment=execution_environment(), timeout=360)
        (OUT/'census-build.json').write_text(json.dumps({k:v for k,v in row.items() if k != 'output'}, indent=2))
        if row['exit_code']:
            raise RuntimeError(row['output'][-5000:])
    finally:
        for name, data in original.items():
            (ROOT/name).write_bytes(data)
fixture = ROOT/'build/pvm-proof-cost/fixtures/pinky'
env = execution_environment(RAGNAROK_PVM_BACKEND='jit', RAGNAROK_PVM_PERFORMANCE='1',
    RAGNAROK_PVM_GUEST='pinky', RAGNAROK_PVM_PRICING='prepared',
    RAGNAROK_PVM_SIEVE_SAMPLES='13', RAGNAROK_PVM_SIEVE_CLOCK='1',
    RAGNAROK_PVM_SIEVE_INPUT=fixture/'input-1.bin', RAGNAROK_PVM_SIEVE_EXPECTED=fixture/'expected-1.bin')
run = checks.command([OUT/'receipt-census'], 'census', environment=env, timeout=360)
if run['exit_code']:
    raise RuntimeError(run['output'][-5000:])
clean = '\n'.join(line for line in run['output'].splitlines() if not line.startswith('RECEIPT'))+'\n'
parsed = parse_application(clean, 'jit', 'pinky', 1, require_full=True)
(OUT/'census-semantic.json').write_text(json.dumps(parsed, indent=2))
assert all((ROOT/name).read_bytes() == data for name, data in original.items())
print('PASS: diagnostic key capture, complete Pinky output and native policy; instrumented clocks discarded.')

# Preserve raw copied keys with explicit diagnostics; never reuse these clocks as normal-image timings.
import gzip
from collections import Counter
counts = Counter(line for line in run['output'].splitlines() if line == 'RECEIPT-MISS' or line.startswith('RECEIPT-HIT,'))
assert counts == {'RECEIPT-MISS':4653, 'RECEIPT-HIT,0':140191, 'RECEIPT-HIT,1':50579}
(OUT/'census-counts.json').write_text(json.dumps(dict(counts), indent=2))
(OUT/'census.log.gz').write_bytes(gzip.compress((OUT/'census.log').read_bytes()))
(OUT/'census.log').unlink()
print('CENSUS', dict(counts), flush=True)
