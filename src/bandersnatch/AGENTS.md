# Bandersnatch implementation instructions

- Use the current Gray Paper's Draft 35 Thin v1 profile, qualified in
  `spec/bandersnatch-thin-qualification.md`: pristine ark-vrf 0.7.0 commit
  `ae4b18f50e5a0b5a62fde4d7af9906a8f17e2cd2`, suite `Bandersnatch-SHA512-ELL2-v1`.
  Follow `spec/ark-vrf-070-qualification.md` for the one-I/O scope, Draft 37 reference
  evidence and retained Draft 35 domain/identity decisions. Keep `hedged-nonce` disabled.
  Do not select the RFC-padding v2 suite. Preserve the maintained 96/784-byte ABI,
  transcript/nonce separation, canonical/subgroup checks, checked identity policy,
  locked builds, source/SRS hashes and native ring/domain policy. Never use
  `new_without_blinding`, insecure seeded setup or unsafe vector features in production.
- Historical IETF evidence is archived in `spec/bandersnatch-release-reference.md`;
  historical published tickets are not current Thin parity. Source discrepancies and
  current consumer evidence belong in `spec/bandersnatch.md`. Passing vectors is not an audit.
