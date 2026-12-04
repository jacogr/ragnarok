# GP539 vector qualification

The selected `vectors_preview` source now follows immutable merged master. See
[the December 4 identity refresh](#merged-master-identity-on-december-4). The earlier
sections retain their historical pins and qualification limits.

## Scope and authority

The maintainer authorized this vector upgrade on 2026-10-30. Gray Paper
`1fa8cbc7e7ec3e60d09f8e704911a89c6837ce1d` remains primary authority.
The canonical `jam-conformance/jam-test-vectors` `gp-next` pin advances from
`23061ae1f9b51171c01387e7dde0f15794c98e24` to
`d7b73e396d2f872fcfca37cbbb7d7869675d34d6` (Regen STF vectors for GP 539).
This is unreleased branch data, not a new published vector release.

## Integration

The upstream commit changes 519 paths; 108 of the 379 previously consumed source paths
change. Selected source hashes are refreshed from exact immutable Git bytes.
The account and report-policy references now preserve the published supervisor,
supervisor-creation-slot and supervisor-balance fields rather than synthesizing zeroes.
The live-transfer projection retains its 100-unit credit; its published starting balance
changes from 227738 to 229035. Historical 89-byte trace metadata remains explicitly
projected into the current 105-byte layout, with its original provenance.

The Safrole source bytes and derived Bandersnatch vectors are unchanged. Updating
`official_jam.commit` changes the crypto pin-file hash, so the six JAM input witnesses
and their dependent report/descriptor hashes are refreshed without changing signatures,
crypto commitments, state values or observations. Historical mixed-profile signed-trace
refusal evidence retains its original source revision.

## Completion checks and limits

Require exact source provenance, independent account/width/root/credit references,
native account/report-policy/credit consumers, and the full CI run on the top fuzzing
PR. This pin upgrade does not claim complete execution parity for every upstream
accumulation case. Eight new JSON scenarios (four per population), including junior
transfers and supervisor discard/control cases, now supply both transition phases to
the independent/native account metadata corpus, with literal field-offset checks and
nonzero supervisor identities (these cases retain zero creation slots and balances). This covers serialization, not full execution
of those scenarios; existing independently authored current-STF supervision coverage
is retained.

## Restored junior services in the November 19 preview

The separate unreleased `vectors_preview` advances from
`e941b86247ec42faa206132ef895347e9fc70443` to
`7175ee4d98ae2d3132e45101497a2691b24bb683`. The exact Git diff has 503
modified paths and 28 additions, comprising 14 new Tiny/Full JSON and binary
pairs and the regenerated report and accumulation cases. The historical vector
gitlink at `a49f241a791f559d1502dc1b0b5328372995e375` remains the source for
historical consumers. Released [GP 0.8.1](graypaper-0.8.1.md) governs the runtime.
[Upstream comparison](https://github.com/jam-conformance/jam-test-vectors/compare/e941b86247ec42faa206132ef895347e9fc70443...7175ee4d98ae2d3132e45101497a2691b24bb683)

The restored `ServiceInfo` schema carries the supervisor ID and creation slot
after the code hash and the protected balance after the ordinary balance. It
matches the current 105-byte metadata codec. The report policy suite uses the
preview's actual metadata, rosters and credentials for seven cases per
population. The independently encoded input and the parent metadata match the
paired binary. Both populations use the shipped gas presets. The Tiny preview
rejects `too_high_auth_gas-1` and `too_high_work_report_gas-1` at its old
50M and 10M ceilings. The signed inputs pass the client's 235M and 47M shared
ceilings. The Tiny refinement override and bundle limit still agree with the
expected preview verdicts.

The initial accumulation planner checks 13 cases per population, including the
seven new junior-service and transfer scenarios, three recreation forms with
later work or transfers, recreation within one invocation, and both ejector
orders. It uses the paired input bytes, compares exact C.2 service inputs and
checks the selected gas prefix. The Full 16.45B boundary cases defer the second
report. In the corresponding Tiny cases the client's 94M budget floor admits
both reports initially, while the published inputs use an upstream 20M block
profile. The independent account corpus separately verifies 168 pre/post
metadata records against the paired binaries and exercises the native codec.

These fixture checks cover report policy, initial accumulation planning and
account serialization. Independent native execution checks cover host call 29,
ejection and reserved-ID recreation, deferred and annulled transfers, retained
provisions, and rollback of junior creation and privilege effects. Complete
posterior state and upstream guest gas totals remain outside the qualification.
The preview upgrade leaves host pricing and the documented compatibility
decisions in force.

## Regenerated November 30 preview

The maintainer authorized advancing the unreleased `gp-next` preview from
`7175ee4d98ae2d3132e45101497a2691b24bb683` to
`af667627ba4bb26baf214d1ac049ba4d202ba2c8` on 2026-11-30. The live branch
resolved to the target during qualification. Released Gray Paper 0.8.1 at
`b7044addaf48a09f235531f6188c5e7418bed410` governs the client.

The fourteen-commit advance merges additional edge cases and regenerates
accumulation vectors and traces. The complete tree comparison records 2,378
changed paths. Within the existing 228-path preview scope, 54 hashes change,
covering the changelog, accumulation documentation and the JSON/binary pairs
for thirteen selected scenarios in each population. The remaining recorded
report, assurance, preimage, statistics and codec inputs retain their bytes.

Selected account metadata is read from the regenerated JSON and matched in order
against the paired binary for both transition phases. The native account codec
checks the resulting records. The accumulation planner retains the paired report
prefix and selected gas-prefix checks. The report-policy consumer retains both
populations' metadata, credentials and expected verdicts. These checks qualify
the recorded consumer scope and its regenerated inputs. Complete posterior
execution and upstream guest gas totals remain outside this qualification.

The documented Tiny 20M preview budget versus the client's 94M planner floor,
shared report gas ceilings, fixed service keys, compact statistics gas encoding,
supervision and historical source identities retain their established decisions.

Observed local qualification passed all 228 recorded source hashes, 31 selected
Python reference/provenance checks and the native `state_accounts`,
`report_policy` and `accumulation_round` suites. The latter two each retained
flat occupied memory across 1,000 ARC cycles. Inventory and checked-in fixture
provenance checks also passed. Five Python checks initially required access to
missing historical Git blobs and passed when retried with that access.


## Merged master identity on December 4

The maintainer authorized following upstream master after the former `gp-next`
content merged. On December 4 the upstream branch query returned master at
`3044cc34256adc5fad4699935d04c24a41e7e5cd` and no `gp-next` branch. The separate
`vectors_preview` pin now selects that immutable master commit. Its complete Git
root tree is `e549fd6289cd1dc8c84ce1496b1a494ba72fdbb8`, identical to the previously
qualified `af667627ba4bb26baf214d1ac049ba4d202ba2c8`. The full local Git diff is empty,
including every path outside the selected 228-source consumer scope.
[Immutable source](https://github.com/jam-conformance/jam-test-vectors/tree/3044cc34256adc5fad4699935d04c24a41e7e5cd)

This records a merged master snapshot, not a published vector release. The
`vectors_preview` key and `junior-services-preview` profile remain compatibility
identifiers for the same partial qualification. All 228 blob hashes, six qualified
consumers and their coverage limits are unchanged. Historical vector gitlink
`a49f241a791f559d1502dc1b0b5328372995e375`, its branch-era provenance and the current
released GP0.8.1 authority `b7044addaf48a09f235531f6188c5e7418bed410` are preserved.
No decoder, runtime predicate, gas profile, complete posterior execution claim or
upstream guest-gas qualification changes with this source identity refresh.
