# Nonempty guests through the JAM fuzzer interface

Current target authority is GP0.8.1 at `b7044addaf48a09f235531f6188c5e7418bed410`,
with jam-conformance/jam-fuzzing fuzz-v1 pinned at
`5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a`. The original guest qualification
under GP `1fa8cbc7e7ec3e60d09f8e704911a89c6837ce1d` remains historical evidence.
This increment executes the existing independently authored report/guest STF
references through the actual fuzz backend. It introduces no generated campaign,
upstream fixture change or relaxed GP predicate.

A shared exact-input replay driver receives independently calculated complete
seed checkpoints and signed blocks. Initialize transports the entire rootless
map under explicit bounds; ImportBlock uses the actual current candidate/PVM
pipeline. GetState uses the exact full sealed header identity. Expected maps and
roots are calculated by the independent references before native execution;
observed native results never calculate the next expected answer.

The report-to-guest corpus includes35 imports across five frozen chains and15
actual guest executions. Reporting, assurance release, grouped operands, storage,
yield and checkpoint/exceptional selection affect complete returned maps. Every
block also receives an invalid prior-root attempt, proving that failed imports
preserve the selected header and full state before the genuine block executes.
The original complete seed remains queryable after history-window eviction.

The `jam_fuzzer_` source-owned corpus declaration joins the existing Fuzz / JAM
job automatically. Live generated campaign validation remains pending a compatible
engine. Subsequent work extends effect families, exceptional/deferred behavior,
fork isolation and the separate seed header/state-clock compatibility boundary.

Storage/preimage coverage adds the complete frozen effect, request-lifecycle and
provision-lifecycle references:70 additional imports. Cases cover nonempty
preimage extrinsics, storage creation/replacement/deletion, panic rollback,
checkpoint retention, request creation/forgetting and selected queued provision
relevance/fulfillment. Every namespace byte, account footprint, C13 statistic,
C16 output and root is part of each whole-map comparison. The replay build is
shared across independent source-owned corpus declarations, preserving separate
inputs, logs and verdicts. Observation-only references are selected explicitly;
unsupported or incomplete streams still fail closed.

Transfer coverage groups direct, supervised and forwarded delivery with funding
pools, admission/gas boundaries and ordered memo effects. Six independent frozen
references contribute168 complete-map imports. Incoming/outgoing amounts, queued
and immediate delivery, recipient thresholds, gas costs, memo-selected storage,
checkpoint/panic selection, service balances, statistics and outputs are compared
through the actual fuzz backend. Each invalid prior-root attempt must leave the
entire selected state untouched before the genuine transfer-bearing block runs.

Account lifecycle coverage groups creation, code upgrades, incarnation-bound
supervision, retirement/refunds and manager handoff. Five independent references
contribute150 complete-map imports through the fuzz backend. Selected and rolled
back account/request namespaces, balances, newly derived IDs, privilege state,
code availability, statistics and outputs remain part of the exact returned map.
Repeated report releases exercise the selected code and authority in subsequent
blocks rather than checking an isolated host-call result.

Privileged role coverage groups full authorization queues, assigner/manager
precedence, validator designation and rotation, nonempty bless allowances,
revocation and incarnation eligibility. Six frozen references contribute202
complete-map imports. Local test-host ceilings explicitly admit4096-byte code
preimages and2560-byte queue copies. The protocol code-size gate remains separate:
authored4096-byte eligible-code profiles and the512-byte oversized-code control
retain their exact independently configured Parameters.

Replay may carry a full canonical122-byte host Parameters tuple alongside each
seed in its local test input. These trusted host settings never enter fuzz-v1
Initialize bytes and are never inferred from state contents or roots. Profile
counts and widths are checked before native execution, and each new chain resets
to its declared host configuration. This keeps code eligibility, resource policy
and actual GP validation distinct while comparing all posterior privilege,
authorization, roster, account, gas/statistics and output bytes.

Supervised foreign-effect coverage adds160 full-map imports for foreign storage,
request/provision changes, code upgrades, conflict selection and supervisor
handoff. The selected namespace version, checkpoint/panic outcome, foreign versus
self modified sets, incarnation authority, balances, statistics and output roots
are all observed through exact-header GetState. Existing independent references
and fixtures remain unchanged; no special execution or GP-validation path is used.

Funding and incarnation coverage groups reserved-ID creation, executable child
readiness, funded retirement/recreation, foreign creation/transfers, incarnation
authority and queued old-incarnation reports. Eight frozen independent references
contribute321 complete-map imports. Funded profiles explicitly retain their
7/1/100 deposit Parameters; zero-deposit profiles retain their original tuple.
The full maps include selected source pools, reserved IDs, account footprints,
refunds, replacement code, stale authority and reports queued before recreation.

Deferred and exceptional execution coverage combines dependency waves, exact
residual-budget admission, deferred retention/drain, prepaid-block and host gas
exhaustion, pooled operands and late code fulfillment. Four frozen independent
references contribute464 complete-map imports. Retained ready rows, processed
prefixes, selected checkpoints, gas/statistics and delayed preimage visibility
are compared through ordinary ImportBlock/GetState; no execution retry or
retroactive code availability changes the expected phase ordering.

Epoch composition adds418 full-map imports across retained report draining,
skipped-slot ready expiry, preimage lifecycle and supervised/privileged/funded
account effects. Independent signed boundary markers, entropy, validator rosters,
ready/history rings and statistics are checked together with guest namespaces and
outputs. Authorization code limits and funded deposit profiles remain explicit
per-chain Parameters; the512-byte oversized-code control remains intact.

Guest fork isolation adds15 genuine guest-bearing siblings across all five
storage/yield/checkpoint/panic modes, alongside35 original-last imports. Each
alternative quorum executes against the exact original parent's map and ancestry;
its50 full-map expectations are calculated independently and frozen before native
execution. After an invalid prior-root attempt, both selected and sibling maps
remain intact. Original-last imports preserve queryable sibling maps, and later
direct extension retires the old sibling group. No observed variant calculates
the expected original continuation.

The fuzz backend derives the report lookup-age predicate from its authoritative
host Parameters (GP reporting_assurance.tex `limitlookupanchorage`), rather than
accepting an independently conflicting candidate-policy value. Resource ceilings
remain explicit policy. Contradictory-policy controls prove that age14400 admits
recent proved reports despite policy0, while age0 rejects a prior lookup despite
policy14400 with the genuine LookupTooOld result and unchanged whole map/head.

A new independent aging reference supplies35 complete-map imports with GP lookup
age14400 and expunge period19200. Reports use recent ancestors with actual child
header evidence; releases at19201 and19203 test exact equality versus strict
expiry of a removal recorded at1. Restoration, live requests, panic and checkpoint
selection compare all namespaces, footprints and statistics. Historical zero-age
fixtures remain unchanged and are not promoted as GP-valid report-admission cases.

Genesis-like header/state clocks are now supported at the explicit fuzz seed
boundary (pinned fuzz-proto README Initialize note). A private immutable snapshot
marker prevents marked seeds entering ordinary genesis views or child insertion;
exact-view comparison retains that marker. The existing fuzz-only origin remains
in force for every report certificate and chain update. Only a marked seed in a
fuzz view selects independent clock pairing. The shared transition still requires
child.slot > seed.header.slot and child.slot > state.C11, exact parent hash,
prior-state and extrinsic roots, signatures, Safrole and all later GP checks.
Ordinary capture and every successful successor retain strict clock equality.

Five independently authored slot0/header and slot1/state pairs contribute ten
whole-map imports and20 guest invocations, including nonempty preimage extrinsics,
storage and checkpoint/panic selection. Seed maps and headers are supplied exactly
as authored; no input is rewritten during Initialize. Native controls reject
children at either lower bound and a child earlier than an independently supplied
later header, preserving complete state. Missing/malformed required application
chapters still report local SeedContextFailure.

Checkpoint continuation adds35 independently calculated complete-map imports with
15 fresh reseeds across the five guest modes (20 sessions). Each restart receives
the exact independently calculated checkpoint and actual last full header. Its
single declared parent hash/slot fact is proved by that real seed child's parent
and prior-state fields. Subsequent reports use that recent anchor; no full child
header or root is reconstructed from a membership fact. Removing the membership
in an otherwise identical native control reports local MissingLookupAnchor,
preserves the complete seed and never becomes a consensus Error.

Real-entry socket verification now executes the independent report-driven guest,
guest-fork, mismatched-clock seed and checkpoint-continuation references through
`src/ragnarok.nim serve-fuzz`:130 signed imports,15 guest siblings and35 fresh
negotiated sessions. Every import follows a protocol Error for an invalid prior
root and an exact selected-map rollback query. Every returned root and full State
frame is compared with the independently calculated map; original-last sibling
maps and retained seeds are queried. A reconnect seeded identically cannot query
the prior session's executed guest child. Expected frames and explicit host profile
are frozen before process startup. The owning E2E workload and Fuzz / JAM group
both require these assertions; no engine campaign is claimed.

The final CI gate requires matched native transcript hashes and complete real-entry
work counters. The socket plan calculates expected import/session/sibling/query
counts before launch; observed counters increment only after the corresponding
successful exchanges. CI rejects missing, partial or inconsistent evidence even
when a caller supplies a success flag. This preserves the distinction between
fixed independent interface validation and pending generated engine campaigns.
