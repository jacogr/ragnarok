# Native JAM fuzzer-v1 wire boundary

Authority is the pinned jam-conformance/jam-fuzzing commit
5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a, specifically
fuzz-proto/fuzz-v1.asn and fuzz-proto/README.md. The Gray Paper remains the JAM
protocol authority; the tooling pin does not establish exact GP compatibility.

The native state/fuzz/protocol module owns all seven published discriminants:
PeerInfo, Initialize, StateRoot, ImportBlock, GetState, State and Error.
Peer identity contains E1 fuzzer version, E4 feature bits, three-byte JAM/app
versions and a compact UTF-8 name. Versions and unknown feature bits are
preserved as declarations; negotiation and compatibility are session decisions.

Initialize composes a schema-bound Header, compact KeyValue sequence and at
most 24 Tiny, 600 Fuzz or 14,400 Full ancestry entries of E4 slot plus32-byte header identity. State has the
same KeyValue sequence with no advertised root. Complete records are scanned
before input-derived allocation, then captured through the ordinary complete
StateStore with an independently recomputed opaque root. Duplicate keys,
noncanonical counts, malformed/truncated extents and resource overruns refuse
ownership. Opaque capture never supplies raw logical identities or chain trust.
ImportBlock uses the existing current structural block codec; it runs no STF.

Private immutable acyclic owners retain complete original wire and validated
children. Getters reject default owners and wrong message kinds. State/map,
header and block children retain their own immutable ownership; ancestry and
wire output are detached copies. Every failed result contains its reason only.
Outgoing PeerInfo, StateRoot, State and Error constructors preserve exact byte
budgets. State export uses deterministic complete-map key order. Error encoding
provides no license to classify internal failures as consensus import errors.

Transport helpers validate one E4 payload length before allocation and encode
one complete message with that exact prefix. Empty/oversized lengths, malformed
prefix extents and source/output-limit refusals never grant a successful frame.
A socket server, session transitions and authenticated block import are later
layers; this module opens no listeners and installs no chain state.

The source-owned corpus uses all 1,684 exact binary/JSON messages from the pinned
known examples, retaining every source SHA-256 and per-version outcomes. Independent
current-Tiny references select 1,049 structural successes and 635 typed refusals.

| Source version | Messages | Accepted | Refused |
| --- | ---: | ---: | ---: |
| 0.7.0 | 470 | 240 | 230 |
| 0.7.2 | 408 | 214 | 194 |
| 0.8.0 | 398 | 215 | 183 |
| 0.8.1 | 408 | 380 | 28 |

The December 3 extension preserves every historical payload hash and expected
verdict. Across the complete corpus there are nine HeaderFailure and 626
BlockFailure outcomes. Both new GP0.8.1 Initialize headers declare sentinel
author 65535, outside the current Tiny author domain; 26 ImportBlock inputs fail
current structural checks. Their bytes are preserved and limits are not widened
to admit them. These sessions therefore cannot be claimed as successful whole
session STF replay against our target.

The accepted State witness also compares the entire independent canonical checkpoint
and recomputed root. All seven discriminants have upstream witnesses. The deliberately
faulty historical session remains intentionally faulty, not a golden STF chain.
These numbers describe codec outcomes, not execution of published sessions or a live
GP0.8/current-gp-next fuzz campaign. Native unit witnesses separately cover
valid current-profile Header/Block composition, all kinds, absent/wrong-kind
owners, zero and nonempty ancestry, immutable copies, compact/UTF-8 failures,
duplicate keys and exact frame/output boundaries. Private-field guards, pinned
formatter idempotence, source-owned registry/inventory and maintained native
execution cover the codec layer. The known upstream fuzzer remains the planned
campaign driver; no replacement campaign generator is introduced.
