# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Private bounded continuation probes; production receipts remain byte-for-byte unchanged."""
from pathlib import Path
ROOT=Path.cwd()
p=ROOT/'src/pvm/internal/handler_fusion.nim';s=p.read_text()
start=s.index('    let token = off+1',s.index('  proc flatFusionEntry('))
body=s[start:]
assert body.endswith('    next\n')
body=body[:-len('    next\n')]+'''    inc completed
    if completed >= 16 or f.info.blockCharged: return next
    # Preserve all three dispatcher bounds before selecting another live worker.
    if uint64(next) >= uint64(f.arguments.len) or uint64(next) >= uint64(f.sites.len):
      return flatLocal(f, current, oracle.StepError.BackendFailure)
    if f.handlers[int(next)] != flatFusionEntry: return next
    current = next
'''
# Each physical entry retains the exact source receipt and final live checks.
body=body.replace(' off', ' current').replace('(f, off,','(f, current,')
s=s[:start]+'''    var current = off
    var completed = 0
    while true:
'''+''.join('  '+line+'\n' if line else '\n' for line in body.splitlines())
p.write_text(s)
