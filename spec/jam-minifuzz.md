# Pinned upstream minifuzz interoperability

Scope: execute the unchanged minifuzz script from conformance commit
`dd4fae5957717eed3ff7113935597933b0b8d6ab` against actual `serve-fuzz`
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

Current replay pins jam-types-py at immutable commit
`954e53b1d657d0430c3561279236871cdcd4f9ba`. The archive SHA-256 is
`f4406619e3b749542e1df171ef6e647f20a401c70d2bbcb67d9b358d98053469`.
The delta from the previous pin removes `anchor` from `AvailAssurance` and
sets the package metadata to 0.8.1. Compact validator activity counters and
supervised service metadata retain their current encodings.

On 2026-11-30 the default branch and the restored `v0.8.1` Git tag both resolved
to this commit, and the release endpoint returned `v0.8.1`. The morning watch
had observed 404 responses for the tag and release. The immutable commit and
archive digest identify the qualified source independently of publication state.
[Upstream release](https://github.com/jam-conformance/jam-types-py/releases/tag/v0.8.1)

The current launcher now relies on the pristine upstream assurance schema.
It verifies the minifuzz script's source hash before execution. Literal 67-byte
Tiny and 109-byte Full records, truncated prefixes and obsolete anchored or
trailing records qualify the codec directly. Whole-map socket replay compares
complete request and response bytes independently of decoded objects and
retains the real mismatch controls.

Qualification on 2026-11-30 passed eight independently prepared Tiny and Full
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
