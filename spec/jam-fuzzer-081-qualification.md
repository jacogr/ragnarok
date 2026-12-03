# December 3 GP0.8.1 fuzzer qualification

This bounded qualification coordinates the conformance gitlink at
[`5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a`](https://github.com/jam-conformance/jam-fuzzing/tree/5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a)
with current jam-types-py
[`8c89109cd1ae685508601816c3c6491cfd0f2611`](https://github.com/jam-conformance/jam-types-py/tree/8c89109cd1ae685508601816c3c6491cfd0f2611).
The archive digest and selected source hashes live in the corresponding pin files.
Historical GP0.8.0 Python types remain isolated at
`f29e24d061e62e28f5b0ceadbfe6f31f7b1c9115`. Codec wheels and jam-codec are unchanged.
The Gray Paper remains GP0.8.1 at `b7044addaf48a09f235531f6188c5e7418bed410`;
the gp-next vector preview remains `af667627ba4bb26baf214d1ac049ba4d202ba2c8`.

## Qualified boundaries

The new corpus adds 408 GP0.8.1 messages without changing any historical payload
hash or expected verdict. The maintained native corpus passes all 1,684 messages,
with 1,049 structural captures and 635 typed refusals. Two new Initialize records
retain author 65535, outside Tiny's domain. These published sessions have no whole
session STF success claim. See [wire qualification](jam-fuzzer-wire.md).

The Python source delta adds Fuzz geometry and renames JamSpec value 1 from large
to fuzz. The unchanged minifuzz CLI still accepts only Tiny and Full. Separate
codec and native boundary checks cover Fuzz; no vendor patch, profile substitution
or live campaign result is implied. Python BoundedVec does not enforce its
maximum metadata; native ticket tests enforce 3, 4 and 16 and refuse each next count.
See [schema qualification](jam-minifuzz.md#schema-releases).

The production target now advertises GP0.8.1 instead of GP0.8.0. Exact version
negotiation remains mandatory. Private socket checks for Tiny, Fuzz and Full
refuse an obsolete peer, enforce ancestry caps 24, 600 and 14,400, and recover
through three subsequent valid sessions per profile.

The pristine minifuzz process completes 27 independently prepared sessions from
`current_stf_report_guests`, `jam_fuzzer_checkpoint_guests` and
`jam_fuzzer_full_profile`. All 284 exchanges and 88 imports match complete expected
maps. Both host profiles retain the deliberately corrupted-reply control and
require the actual upstream mismatch diagnostic, including its false zero exit
status. This is scoped Tiny/Full replay, not execution of an external campaign.

## Bounded external report assessment

The unmerged [validators-management report](https://github.com/jam-conformance/jam-fuzzing/pull/228)
at immutable head `1739ff75761f430aba5532c27611d84fe337d72e` concerns another client.
It is evidence to assess, not protocol authority or a confirmed Ragnarök failure.
Only report `1796141770_9591` and trace steps 35 and 36 were fetched. No external
campaign scripts ran. Exact source SHA-256 identities are recorded below.

| Source under fuzz-reports/0.8.1 | SHA-256 |
| --- | --- |
| reports/jamforge/1796141770_9591/report.bin | `3c99c58ad0406f62808998abd42246bd6c1551db808af3a57e30b70f84f1ff8b` |
| reports/jamforge/1796141770_9591/report.json | `08f4f2e000d0f2ea8776bda787a01ce537c44c4d8118d6e0a831a50e99d6118c` |
| traces/1796141770_9591/00000035.bin | `a32a5a52e4a018d3262d2ddd50065b27369aafa2e6b5e9deb1bc52ec6a9f89e8` |
| traces/1796141770_9591/00000035.json | `68b70406c7c88b6919ffa716094da8418bc3c597422a60d0dc158cae57f23995` |
| traces/1796141770_9591/00000036.bin | `d787c4931f186e001c3c6e375e27a4d5c5ab7ff264c8234f53fc74f5c1ce7523` |
| traces/1796141770_9591/00000036.json | `ac7fe63958e236b5637e5384c8857ca9292ebac4e3fd7420b58bfe02546f825c` |

Pinned public decoders consume each complete binary extent and match its JSON.
Independent tree construction reproduces all advertised pre/post state roots.
Step 35's complete post map equals step 36's pre map. The exact step 35 header
hash equals step 36's parent. Public decoder cursors extract original header,
block and map byte ranges without rebuilding their contents. The upstream enum
encoder cannot reencode dict-backed WorkResult/FuzzerError mappings; it was not
patched or used to manufacture replay inputs.

The environment-only Tiny target accepts the exact step 35 header and complete
post map. Its StateRoot and GetState replies match the independently verified seed.
Importing the exact step 36 block closes the local session with CandidateFailure /
CompletionFailure. Guarded native diagnostics narrow this to SequenceFailure /
InitialFailure / GuestFailure / ServiceFailure. The process remains available.
The service failure is an unqualified local gate for this external checkpoint,
not evidence of a protocol-invalid block. It produces no state-root
reply, so this assessment does not reproduce the reported gamma/key04 mismatch
or establish a successful transition. The report's expected root is
`7bd292640396cad5b9c3cd13d4ca045fd94ccd0948bb05ac9c7aca63a0b8670f`;
the other client's reported root is
`a3932f7e061c5b1b406f9eaac4c6ed28601b9e02cb7279e6b311c37545bdc542`.


## Local verification

The checked ARC/Clang ThinLTO production build, `make unit SUITE=fuzz_target`, the
maintained native wire corpus, 33 scoped Python tests, inventory, fixture provenance
and the pinned formatting check pass. The Fuzz socket reference separately passes
17 sessions, 67 imports and 171 complete state queries, including its 67 consensus
rejection controls, retained guest siblings and isolated reconnect. GP, vectors,
cryptography, production resource ceilings and historical schema pins are unchanged.
No external campaign or heavy CI was requested.
