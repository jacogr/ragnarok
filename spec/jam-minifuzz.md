# Pinned upstream minifuzz interoperability

Scope: execute the unchanged minifuzz script from conformance commit
`5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a` against actual `serve-fuzz`
with independently calculated whole-map traces. The current target follows
GP0.8.1 at `b7044addaf48a09f235531f6188c5e7418bed410`. The original qualification
under GP `1fa8cbc7e7ec3e60d09f8e704911a89c6837ce1d` remains historical evidence.
GP, VRF, vectors and historical fixtures remain unchanged by this tooling layer.
The selected minifuzz script is byte-identical to the previous conformance pin. This is fixed-trace upstream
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

Current replay pins jam-types-py at immutable commit
`8c89109cd1ae685508601816c3c6491cfd0f2611`. The archive SHA-256 is
`18e82ffaf36b736f7907b878bc687e7dab9a0db7f4491314a728ddde5bf97664`.
The December 3 delta from `954e53b1d657d0430c3561279236871cdcd4f9ba` changes
exactly two source files. JamSpec wire value 1 is named `fuzz` instead of `large`;
Fuzz geometry adds 255 validators, 60 epoch slots and four tickets per block.
Package metadata remains 0.8.1. Parent-free assurances, compact validator activity
and supervised service metadata retain their previous encodings.

The pristine minifuzz CLI still accepts only `tiny` and `full`. An actual CLI
negative control requires `--spec fuzz` to fail; no source patch or profile alias
pretends this is a Fuzz replay. Separate codec checks qualify Fuzz record geometry.
Literal assurance sizes are 67 bytes Tiny, 77 Fuzz and 109 Full. Truncated prefixes,
obsolete anchored records and trailing bytes are refused. Validator key vectors,
ticket extrinsics and epoch ticket marks round-trip at each profile's geometry.
Upstream BoundedVec publishes a maximum but does not enforce it in its inherited
decoder. The native target tests enforce ticket counts 3, 4 and 16 and reject the
next count. Python decoding supplies no production count-validation authority.

The current launcher verifies the pristine minifuzz script's source hash before
execution. Whole-map socket replay compares complete request and response bytes
independently of decoded objects and retains real mismatch controls. See the
[December 3 qualification](jam-fuzzer-081-qualification.md) for the current pin.

Historical qualification of the previous pin on 2026-11-30 passed eight independently prepared Tiny and Full
guest sessions, with 129 exact exchanges and 47 accepted imports across two host
profiles. Each profile's deliberately corrupted reply triggered the real upstream
mismatch diagnostic despite its zero process exit status. Fourteen codec,
historical-isolation and replay-plan tests, thirteen provenance tests, inventory
and fixture-provenance checks passed. This qualification covers the selected
guest replays. The optional complete replay was stopped during plan preparation.

For GP 0.8.0 sessions, `setup_jam_minifuzz.prepare(schema='0.8.0')` returns the
pristine upstream script and an isolated environment containing the original
schema at `f29e24d061e62e28f5b0ceadbfe6f31f7b1c9115`. Launch that script directly
with `python -S` and the returned environment to retain anchored assurances,
fixed-width activity counters and 89-byte service metadata. Each invocation
selects exactly one schema. Current and historical records are qualified in
separate subprocesses against independently encoded bytes.
