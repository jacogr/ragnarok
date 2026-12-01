# ark-vrf 0.7.0 qualification

The maintained provider advances from 0.6.2
`439242a5bf3a142e720cb907fb39d134f1d09192` to
[0.7.0](https://github.com/davxy/ark-vrf/tree/ae4b18f50e5a0b5a62fde4d7af9906a8f17e2cd2)
`ae4b18f50e5a0b5a62fde4d7af9906a8f17e2cd2`. GP0.8.1
`b7044addaf48a09f235531f6188c5e7418bed410` still cites Draft 35 in
`biblio.bib`. Its v1 suite and the [existing Thin contract](bandersnatch.md)
remain authoritative. The specification gitlink stays at Draft 35
`122f52fb63c6e8eb887aa7416f869aba5075519b`.

## Bridge and nonce scope

The bridge adopts `SecretKey`, `PublicKey`, `IoPair`, `public_key` and `io_pair`.
Secret scalar inspection is restricted to rejecting a zero scalar import through
`expose_secret`. The provider's zeroizing scalar owns its drop behavior. The C ABI
continues to expose opaque owners, 96-byte Thin signatures, 784-byte ring proofs,
144-byte commitments and 32-byte public keys and outputs. Validation, checked
canonical/subgroup decoding, unwind containment and publication only on success
remain in the bridge. The input constructor still hashes bounded raw context bytes.

All four Thin/ring signing and verification calls supply exactly one application
I/O pair. Thin's internally prepended `(G,Y)` pair is part of its scheme transcript.
The release's cross-version Pedersen/ring nonce warning concerns two or more
application I/O pairs. That warning does not establish a forced key-rotation
requirement for this interface. The qualification checks unchanged deterministic
Thin bytes and seed-derived keys against independent Draft 35 equations, along
with published ring proofs and safe production-feature generation. A future
multi-I/O interface requires separate key-reuse and migration qualification.
The optional `hedged-nonce` feature stays disabled and is refused by build setup.

The release also rejects ring key commitments that cannot enter the backend's
incomplete affine addition, strengthens checked point roles and removes public
construction of caller-chosen affine inputs. Existing bridge inputs already pass
checked canonical/subgroup decoding. No unchecked or multi-I/O bridge path was
identified. These upstream changes alone do not prove an exploitable current
client input or constitute an independent cryptographic audit.

The locked package graph changes the provider version and its direct random-source
edge from `rand` to the already pinned `getrandom_or_panic`. All package versions
outside ark-vrf remain unchanged. Production features stay `std`, `bandersnatch`,
`ring` and `secret-split`. The public SRS bytes and capacity range 1 through 1,023
remain unchanged. Default blinded contexts remain required.

## Draft 37 evidence and retained decisions

[Draft 37](https://github.com/davxy/bandersnatch-vrf-spec/tree/f3a507f771df3a8cff2048df90f90837f1a3319f)
`f3a507f771df3a8cff2048df90f90837f1a3319f` is separately recorded in
`bandersnatch-pins.json`, with exact specification and ring-vector SHA-256 values.
It is clarification and compatibility evidence. The GP's cited Draft 35 remains
the protocol authority.

Draft 37's seven ring vectors are byte-identical to the provider's existing
seven vectors, SHA-256
`feeca28951730f958dfa603450ae6b1b3900df4c4da13a6a851c3ba9f4cf5a56`.
Their commitments and proofs use domain 2,048. The retained Draft 35 ring vectors
use domain 512 and keep SHA-256
`91efb58eaeed3a19664f72113acf8466c691dfb0a6b40bb1f3e121de0833b170`.
Tests preserve both domains and refuse cross-domain verification. Requested
capacity 8 still selects domain 512 and 1,023 selects domain 2,048.
No fixture root is silently replaced to reconcile these domains.

Draft 37 also changes identity-key normalization. The existing Draft 35 decision
is preserved. Noncanonical or non-subgroup encodings substitute the v1 padding
point. A valid identity remains a valid curve encoding through normalization and
is then refused for ring membership. The v1 48-byte hash-expansion prefix,
16-byte challenge and checked identity roles remain unchanged. RFC-padding v2 is
outside the selected profile.

## Completion evidence

Required checks cover the locked production-feature Rust adapter, all seven
Thin and both seven-vector ring domains, official Tiny/Full/padding inputs,
independent seed and deterministic Thin equations, malformed inputs and untouched
outputs, ARC ownership and actual Safrole contextual-signature consumers.
Dependency provenance and declared fixture fingerprint links are refreshed without
changing cryptographic payloads or independently expected state results.
Published mixed-profile signed-trace parity retains its recorded limitation.
Observed local results on 2026-12-01 pass the five locked release-profile Rust
adapter tests and the maintained native corpus with 206 recorded requests. The
corpus reproduces seven Thin vectors, three independently derived seed/signature
cases, seven domain-512 and seven domain-2,048 ring vectors, seven official JAM
tickets, all six authored primitive input records and their eight root checks
(seven distinct roots), and 20 unchanged Full ticket proofs. Safe generation
passes one randomized ring proof and 16 Thin messages. ABI refusal checks cover
99 wrong ordinary widths, 785 wrong ring widths and 64 mutated ring proofs,
with untouched outputs and no panic status. Native ownership and Safrole
authentication suites pass with stable ARC occupancy. The selected 35 Python
reference/provenance/readiness tests, fixture-link integrity and inventory pass.
All 26 refreshed fixture records preserve their behavioral fields.
