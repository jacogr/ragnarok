# Pinned upstream minifuzz interoperability

Scope: execute the unchanged minifuzz script from conformance commit
`3a488be18fe7b94aa1d35bd0d6f8981ec5bbefae` against actual `serve-fuzz`
with independently calculated whole-map traces under GP
`1fa8cbc7e7ec3e60d09f8e704911a89c6837ce1d`. GP, VRF, vectors, historical
fixtures remain unchanged by this tooling layer. The selected minifuzz script is
byte-identical to the previous conformance pin. This is fixed-trace upstream
tool interoperability, not a generated campaign or cross-client STF comparison.

`jam-minifuzz-pins.json` binds the current and historical jam-types-py sources, their codec and
pure-Python dependency wheels by exact revisions/archive hashes. Preparation runs
no upstream installer, package build or global pip operation. Pristine bounded
source trees and exact wheels enter only the subprocess PYTHONPATH; `python -S`
and disabled bytecode/user-site imports isolate the upstream process. Warm source
changes, injected files, unsafe archive members or checksum changes refuse setup.
Make's `minifuzz-tools` and the owning E2E setup provide these dependencies.

Independent guest, sibling, mismatched-clock seed and checkpoint references author
35 sessions,130 signed imports and415 complete request/reply pairs before startup.
All full State responses, roots, exact headers, original-last sibling maps and
retained seeds remain independently calculated. A bounded socket proxy observes
the real minifuzz process and forwards exact bytes to the actual native target.
Every planned request/reply must match, with complete frame/process termination.
No target response constructs an expected file or repairs a later input.

The upstream runner can exit0 after a comparison mismatch. A real negative control
corrupts its last returned State value, requires upstream's decoded mismatch and
zero status, and requires the strict wrapper to fail. CI requires every exchange
plus this control; outer success flags or upstream exit status alone cannot pass.
The source-owned E2E workload and Fuzz / JAM entry include this lane. Logs, trace
pairs, independent hashes and observed frame hashes remain under ignored build/.
Compatible live-engine generated campaign validation remains pending.

Complex-effect interoperability retains all transfer, funded/incarnation,
privileged/allowance, supervised namespace and deferred scheduling sibling groups.
Every chain carries its explicit frozen deposit/code Parameters before startup;
each distinct profile owns a separate actual target process and immutable config.
Complete marker-aware header identities select GetState after epoch rotations.
All raw exchanges, complete maps, sibling queries and original-last continuations
remain strict upstream comparisons. Each host profile has its own real zero-exit
false-success control and cleanup evidence; missing, duplicate or partial profile
results fail the JAM aggregate. The finite test policy admits known4096-byte
code/queue envelopes while preserving GP code-size and deposit checks.

Observed complex replay:242 sessions,1652 signed imports,4494 exact exchanges
across three host profiles; each profile passed its own false-success control.

Epoch-spanning replay additionally covers retained dependency work, skipped-slot
expiry, request/provision lifecycle and mixed supervised/privileged/funded account
composition. Explicit original case bindings supply each deposit/code profile;
marker-bearing headers retain their entire sealed identity for state queries.
Both whole-map sibling replay and actual upstream process replay preserve GP
checks across rotations, skipped epochs and original-last continuation.

Observed epoch-effect replay:43 additional sessions,461 signed imports and1137
exact exchanges across three host profiles, each with its own mismatch control.

## Schema releases

Current replay uses jam-types-py v0.8.1 at
`e16736768c0492eae282377b75bb4c8c01563519`. The pinned archive SHA-256 is
`c21a5691b1aad99e6f26660ef7757738b7411532917f1715ca448d5ec80ba163`.
The file delta is confined to `jam_types/types.py`. Validator activity counters
become compact naturals and the preimage byte count widens to 64 bits.
`ServiceInfo` gains supervisor identity, creation slot and protected balance.
[Upstream release](https://github.com/jam-conformance/jam-types-py/releases/tag/v0.8.1)

The release still declares the anchor in `AvailAssurance`. The current replay
launcher keeps the parent-free registry definition and exact Tiny and Full byte
checks. The whole-map socket replay still compares bytes independently of decoded
objects and keeps the real mismatch control.

For GP 0.8.0 sessions, `setup_jam_minifuzz.prepare(schema='0.8.0')` returns the
pristine upstream script and an isolated environment containing the original
schema at `f29e24d061e62e28f5b0ceadbfe6f31f7b1c9115`. Launch that script directly
with `python -S` and the returned environment to retain anchored assurances,
fixed-width activity counters and 89-byte service metadata. Each invocation
selects exactly one schema. Current and historical records are qualified in
separate subprocesses against independently encoded bytes.
