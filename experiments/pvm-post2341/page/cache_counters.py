# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Temporarily instrument generated cache queries and hits without changing benchmark builds."""
from pathlib import Path

ROOT = Path.cwd()


def edit(name, before, after):
    """Require one exact source match before applying this disposable diagnostic."""
    p=ROOT/name
    text=p.read_text()
    assert text.count(before)==1,(name,before)
    p.write_text(text.replace(before,after))


def instrument():
    """Add only invocation-local counters, read after leaving generated code."""
    edit('src/pvm/internal/native_fusion.nim',
         '  NativeFusionTableBytes* =',
         '''  NativeFusionCacheQueriesOffset* = NativeFusionAddressOffset+8
  NativeFusionCacheHitsOffset* = NativeFusionCacheQueriesOffset+8
  NativeFusionCacheFillsOffset* = NativeFusionCacheHitsOffset+8
  NativeFusionTableBytes* =''')
    edit('src/pvm/internal/native_fusion.nim',
         '  NativeFusionExit* = object',
         '''    cacheQueries*, cacheHits*, cacheFills*: uint64
  NativeFusionExit* = object''')
    edit('src/pvm/internal/native_platform.nim',
         'sizeof(NativeFusionContext) != NativeFusionAddressOffset+8:',
         'sizeof(NativeFusionContext) != NativeFusionCacheFillsOffset+8:')
    edit('src/pvm/internal/handler_stream.nim',
         '  import ./[native_mixed_loop, native_platform, native_fusion]',
         '''  when defined(pvmFusionCacheProbe):
    import std/syncio
  import ./[native_mixed_loop, native_platform, native_fusion]''')
    edit('src/pvm/internal/handler_stream.nim',
         '    flatDispatchSegment(f, entry)\n\n  proc runFlatFusionSegment',
         '''    flatDispatchSegment(f, entry)
    when defined(pvmFusionCacheProbe):
      echo "PVM_CACHE,", context.cacheQueries, ",", context.cacheHits, ",", context.cacheFills

  proc runFlatFusionSegment''')
    edit('src/pvm/internal/arm64_fusion.nim',
         '  proc armFusionCachedStore(',
         '''  when defined(pvmFusionCacheProbe):
    proc armCacheCount(words: var ArmWords, offset: uint32) =
      ## Counter updates borrow X0 only, after any memory pointer is complete.
      cycleLoad(words, 0, 20, offset)
      cycleAddImmediate(words, 0, 0, 1)
      cycleStore(words, 0, 20, offset)

  proc armFusionCachedStore(''')
    edit('src/pvm/internal/arm64_fusion.nim',
         '    let width = nativeMixedLoopStoreWidth(operation.opcode)',
         '''    when defined(pvmFusionCacheProbe):
      armCacheCount(words, uint32(NativeFusionCacheQueriesOffset))
    let width = nativeMixedLoopStoreWidth(operation.opcode)''')
    edit('src/pvm/internal/arm64_fusion.nim',
         '    let hit = words.len\n',
         '''    when defined(pvmFusionCacheProbe):
      armCacheCount(words, uint32(NativeFusionCacheHitsOffset))
    let hit = words.len
''')
    edit('src/pvm/internal/arm64_fusion.nim',
         '    for index in 0..<skip.len:',
         '''    when defined(pvmFusionCacheProbe):
      armCacheCount(words, uint32(NativeFusionCacheFillsOffset))
    for index in 0..<skip.len:''')
    edit('src/pvm/internal/x86_fusion.nim',
         '    if op.opcode < 120:\n      put(code, [0xba',
         '''    when defined(pvmFusionCacheProbe):
      readCycleContextOp(code, [0x49'u8, 0xff, 0x82], NativeFusionCacheQueriesOffset)
    if op.opcode < 120:
      put(code, [0xba''')
    edit('src/pvm/internal/x86_fusion.nim',
         '    let hit = x86WindowBranch(code, 0)',
         '''    when defined(pvmFusionCacheProbe):
      readCycleContextOp(code, [0x49'u8, 0xff, 0x82], NativeFusionCacheHitsOffset)
    let hit = x86WindowBranch(code, 0)''')
    edit('src/pvm/internal/x86_fusion.nim',
         '    for at in skip:',
         '''    when defined(pvmFusionCacheProbe):
      readCycleContextOp(code, [0x49'u8, 0xff, 0x82], NativeFusionCacheFillsOffset)
    for at in skip:''')

if __name__ == '__main__':
    instrument()
