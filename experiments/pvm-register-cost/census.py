# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Capture real compiler placement, source observations and final-call paths in separate disposable images."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

from native_checks import NativeChecks
from setup_nimony import installed
from pvm_jit_platform import native_defines
from pvm_ci_performance import execution_environment, parse_application

ROOT = Path.cwd()
LOWER, FEATURE = sys.argv[1:]
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip() == FEATURE
names = ('src/pvm/internal/native_fusion.nim', 'tests/performance/pvm_sieve.nim',
         'src/pvm/internal/handler_stream.nim', 'src/pvm/internal/handler_fusion.nim',
         'src/pvm/internal/x86_fusion_access.nim')
changed = subprocess.check_output(['git','diff','--name-only',LOWER,FEATURE,'--','src/pvm'],text=True).splitlines()
saved = {name:(ROOT/name).read_bytes() for name in set(names)|set(changed)}
compiler, _ = installed()


def edit(name, before, after):
    """Require one exact match; all instrumented input bytes are restored before the image runs."""
    p = ROOT/name
    text = p.read_text()
    assert text.count(before) == 1, (name,before)
    p.write_text(text.replace(before,after))


def instrument():
    """Print copied metadata only; the native ABI and emitted guest instructions remain unchanged."""
    has_samples = 'samples*: uint32' in (ROOT/names[0]).read_text()
    edit(names[0], 'import ./[dynamic_jump_cache', 'import std/syncio\nimport ./[dynamic_jump_cache')
    edit(names[0], 'func nativeFusionSlot*', '''var registerCensusEnabled {.threadvar.}: bool

proc registerCensus*(enabled: bool) =
  ## Gate final-call source/path output on the diagnostic caller thread.
  registerCensusEnabled = enabled

proc registerCensusActive*(): bool =
  ## Read the diagnostic TLS gate without retaining caller state.
  registerCensusEnabled

func nativeFusionSlot*''')
    edit(names[0], '  # Borrow the fixed cache slot;', '''  if registerCensusEnabled:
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
    edit(names[1], 'import ./pvm_invocation_scope',
         'import ../../src/pvm/internal/native_fusion as register_census\nimport ./pvm_invocation_scope')
    edit(names[1], 'for sample in 0..<samples:',
         'for sample in 0..<samples:\n  register_census.registerCensus(sample == 12)')
    edit(names[2], 'import std/[assertions, bitops]', 'import std/[assertions, bitops, syncio]')
    block_dump = '''    if registerCensusActive():
      echo "RECEIPT-REGISTER-SIZE,", sizeof(NativeFusionBlock)
      for index in 0..<blocks[].len:
        let item {.cursor.} = blocks[][index]
        echo "RECEIPT-REGISTER-BLOCK,", index+1, ",", item.header, ",", item.terminal,
          ",", item.span, ",", item.targets[0], ",", item.targets[1], ",", item.branch.opcode,
          ",", item.branch.slots.aIndex, ",", item.branch.slots.bIndex, ",", SAMPLE_VALUE
        for position in 0..<int(item.terminal-item.header)-1:
          let op = item.operations[position]
          let encoding = nativeReadEncodingOpcode(op.opcode)
          echo "RECEIPT-REGISTER-OP,", index+1, ",", position, ",", op.opcode,
            ",", op.slots.aIndex, ",", op.slots.bIndex, ",", op.slots.destinationIndex,
            ",", encoding, ",", nativeReadOpcode(encoding), ",", nativeMixedLoopStoreWidth(op.opcode)
    var receipts = default(NativeFusionReceipts)'''
    edit(names[2], '    var receipts = default(NativeFusionReceipts)',
         block_dump.replace('SAMPLE_VALUE', 'item.samples' if has_samples else "0'u32"))
    edit(names[3], '    var rank = default(array[1024, uint16])', '''    for sample in probe.samples:
      if sample.token != 0 and sample.count != 0:
        echo "RECEIPT-REGISTER-SAMPLE,", sample.token-1, ",", sample.count
    var rank = default(array[1024, uint16])''')
    edit(names[4], 'when declared(X86Block):', 'when declared(X86Block):\n  import std/syncio')
    edit(names[4], '  func x86FusionAccess*', '  proc x86FusionAccess*')
    edit(names[4], '        result.simd[slot] = next\n        inc next', '''        result.simd[slot] = next
        inc next
    for slot in 0..12:
      echo "RECEIPT-REGISTER-BANK,", slot, ",", result.bank.registers[slot], ",", result.simd[slot]''')


try:
    for role, revision in (('lower',LOWER), ('candidate',FEATURE)):
        for name in changed:
            (ROOT/name).write_bytes(subprocess.check_output(['git','show',revision+':'+name]))
        original = {name:(ROOT/name).read_bytes() for name in names}
        out = ROOT/'build/register-census'
        assert not out.exists()
        out.mkdir(parents=True)
        checks = NativeChecks(out)
        try:
            instrument()
            (out/'instrumentation.patch').write_bytes(subprocess.check_output(['git','diff','--full-index',revision,'--',*names]))
            source = ROOT/names[1]
            row, binary = checks.build(compiler,source,'register-census',
                defines=(*native_defines(),'pvmArm64JitOwnerReceipt'),
                cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),
                environment=execution_environment(),timeout=360)
            if row['exit_code']:
                raise RuntimeError(row['output'][-5000:])
            (out/'build.json').write_text(json.dumps({k:v for k,v in row.items() if k != 'output'},indent=2))
        finally:
            for name,data in original.items():
                (ROOT/name).write_bytes(data)
        fixture = ROOT/'build/pvm-register-cost/fixtures/pinky'
        env = execution_environment(RAGNAROK_PVM_BACKEND='jit',RAGNAROK_PVM_PERFORMANCE='1',
            RAGNAROK_PVM_GUEST='pinky',RAGNAROK_PVM_PRICING='prepared',
            RAGNAROK_PVM_SIEVE_SAMPLES='13',RAGNAROK_PVM_SIEVE_CLOCK='1',
            RAGNAROK_PVM_SIEVE_INPUT=fixture/'input-1.bin',RAGNAROK_PVM_SIEVE_EXPECTED=fixture/'expected-1.bin')
        run = checks.command([binary],'census',environment=env,timeout=360)
        if run['exit_code']:
            raise RuntimeError(run['output'][-5000:])
        clean = '\n'.join(line for line in run['output'].splitlines() if not line.startswith('RECEIPT'))+'\n'
        parsed = parse_application(clean,'jit','pinky',1,require_full=True)
        (out/'semantic.json').write_text(json.dumps(parsed,indent=2))
        (out/'census.log.gz').write_bytes(gzip.compress((out/'census.log').read_bytes()))
        (out/'census.log').unlink()
        (out/'identity.json').write_text(json.dumps(dict(role=role,revision=revision,
            controller_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
            binary_sha256=sha256(binary.read_bytes()).hexdigest(),
            source_seals={name:sha256(data).hexdigest() for name,data in original.items()}),indent=2))
        out.rename(ROOT/('build/register-census-'+role))
        print('CENSUS',role,'passed complete Pinky outputs; instrumented clocks discarded.',flush=True)
finally:
    for name,data in saved.items():
        (ROOT/name).write_bytes(data)
