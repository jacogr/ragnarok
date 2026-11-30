# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Disposable call-local bridge counters, compiled separately from ordinary measurements."""
from pathlib import Path
import re

ROOT = Path.cwd()
FIELDS = ('blocks', 'patched', 'entries', 'probes', 'queries', 'primary_hits', 'secondary_hits',
          'full_checks', 'occupied_primary_misses', 'fills', 'invalid', 'visits', 'hash_words',
          'prefix_words', 'miss_visits')


def edit(name, before, after, count=1):
    """Bind each diagnostic edit to its expected source shape before compiling."""
    path = ROOT/name
    source = path.read_text()
    if source.count(before) != count:
        raise ValueError((name, before, source.count(before), count))
    path.write_text(source.replace(before, after))


def instrument():
    """Keep counters beside the stack-owned receipt table, without changing the native ABI."""
    name = 'src/pvm/internal/native_fusion.nim'
    candidate = 'func sameFusionReceipt(' in (ROOT/name).read_text()
    fields = '''    entries*, probes*, queries*, primaryHits*, secondaryHits*: uint64
    fullChecks*, collisionMisses*, fills*, invalid*, visits*, hashWords*, prefixWords*, missVisits*: uint64'''
    if candidate:
        # The production object already owns both proof locations; append diagnostic state only here.
        edit(name, '    lastOdd: array[1 shl (NativeFusionReceiptBits-1), bool]', '    lastOdd: array[1 shl (NativeFusionReceiptBits-1), bool]\n'+fields)
    else:
        # Preserve the original table geometry and lookup while supplying the same diagnostic fields.
        edit(name, '  NativeFusionReceipts* = array[1 shl NativeFusionReceiptBits, NativeFusionReceipt]',
             '  NativeFusionReceipts* = object\n    primary: array[1 shl NativeFusionReceiptBits, NativeFusionReceipt]\n'+fields)
        source = (ROOT/name).read_text()
        (ROOT/name).write_text(source.replace('memo[index]', 'memo.primary[index]'))
    edit(name, 'func sameFusionPrefix(left, right: NativeFusionPath, last: int): bool =',
         'func sameFusionPrefix(left, right: NativeFusionPath, last: int, counted: var uint64): bool =')
    edit(name, '    if left[index] != right[index]: return false',
         '    inc counted\n    if left[index] != right[index]: return false')
    if candidate:
        # Both predicates count their actual prefix comparisons through one explicit mutable argument.
        source = (ROOT/name).read_text()
        source, count = re.subn(r'tail: uint64\): bool \{\.inline\.\}',
                               'tail: uint64, counted: var uint64): bool {.inline.}', source)
        if count != 1:
            raise ValueError('Candidate predicate signature changed')
        (ROOT/name).write_text(source)
        edit(name, 'sameFusionPrefix(candidate.path, state.path, lastWord)',
             'sameFusionPrefix(candidate.path, state.path, lastWord, counted)')
        edit(name, 'state, lastWord, tail):', 'state, lastWord, tail, memo.prefixWords):', count=2)
        edit(name, '    return candidate.receipt',
             '    inc memo.primaryHits\n    return candidate.receipt')
        edit(name, '    # A companion hit needs no path copy;',
             '    inc memo.secondaryHits\n    # A companion hit needs no path copy;')
    else:
        # The baseline has only its original direct hit path.
        edit(name, 'sameFusionPrefix(candidate.path, state.path, lastWord)',
             'sameFusionPrefix(candidate.path, state.path, lastWord, memo.prefixWords)')
        edit(name, '    return candidate.receipt', '    inc memo.primaryHits\n    return candidate.receipt')
    edit(name, '  if state.visits == 0 or state.visits > uint64(NativeFusionVisitLimit) or',
         '  inc memo.queries\n  if state.visits == 0 or state.visits > uint64(NativeFusionVisitLimit) or')
    edit(name, '    return nativeFusionExit(blocks, entry, next, gas, quota, state)',
         '    inc memo.invalid\n    return nativeFusionExit(blocks, entry, next, gas, quota, state)')
    edit(name, '  let lastVisit = state.visits-1',
         '  memo.visits += state.visits\n  let lastVisit = state.visits-1')
    edit(name, '  let candidate = addr memo.primary[index]',
         '  memo.hashWords += uint64(lastWord+1)\n  let candidate = addr memo.primary[index]')
    edit(name, '  result = nativeFusionExit(blocks, entry, next, gas, quota, state)\n  if result.valid:',
         '''  inc memo.fullChecks
  memo.missVisits += state.visits
  if candidate.visits != 0: inc memo.collisionMisses
  result = nativeFusionExit(blocks, entry, next, gas, quota, state)
  if result.valid:
    inc memo.fills''')
    name = 'src/pvm/internal/handler_fusion.nim'
    edit(name, '    let token = off+1\n    var at = nativeFusionSlot(token)',
         '    inc receipts[].entries\n    let token = off+1\n    var at = nativeFusionSlot(token)')
    edit(name, '    for probe in 0..<slots[].len:\n      let value = slots[][at]',
         '    for probe in 0..<slots[].len:\n      inc receipts[].probes\n      let value = slots[][at]')
    name = 'src/pvm/internal/handler_stream.nim'
    edit(name, '  import ./[native_mixed_loop, native_platform, native_fusion]',
         '  import std/syncio\n  import ./[native_mixed_loop, native_platform, native_fusion]')
    edit(name, '    flatDispatchSegment(f, entry)\n\n  proc runFlatFusionSegment',
         '''    flatDispatchSegment(f, entry)
    echo "PVM_BRIDGE,", blocks[].len, ",", count, ",", receipts.entries, ",", receipts.probes,
      ",", receipts.queries, ",", receipts.primaryHits, ",", receipts.secondaryHits,
      ",", receipts.fullChecks, ",", receipts.collisionMisses, ",", receipts.fills,
      ",", receipts.invalid, ",", receipts.visits, ",", receipts.hashWords,
      ",", receipts.prefixWords, ",", receipts.missVisits

  proc runFlatFusionSegment''')


def parse(raw):
    """Return named per-segment census records; callers independently validate guest/native results."""
    rows = []
    for line in raw.splitlines():
        # Other producer lines retain their ordinary independent parsers.
        if line.startswith('PVM_BRIDGE,'):
            values = tuple(map(int, line.split(',')[1:]))
            if len(values) != len(FIELDS):
                raise ValueError('Incomplete bridge census record')
            rows.append(dict(zip(FIELDS, values)))
    if not rows:
        raise ValueError('Bridge did not execute')
    return rows
