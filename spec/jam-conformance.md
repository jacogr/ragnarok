# Pinned JAM conformance tooling

The maintainer selected the latest main revision of
[jam-conformance/jam-fuzzing](https://github.com/jam-conformance/jam-fuzzing) on 2026-12-03.
5cdb33266b388bbcdb8f0b2ae880fd4ce5d3411a. The recorded gitlink and
jam-conformance-pins.json bind that immutable revision, the fuzzer-v1 schema,
protocol documentation, minifuzz self-test and CLI workflow/target management
scripts. Selected upstream file SHA-256 identities are checked by Python discovery.

The canonical repository is now `jam-conformance/jam-fuzzing` (formerly
`davxy/jam-conformance`). The local `vendor/jam-conformance` path is retained. This is the actively maintained upstream,
rather than the older w3f mirror.
The selected workflow supports a prebuilt polkajam-fuzz through
POLKAJAM_FUZZ_BIN; access to its source workspace is not a prerequisite.
The live campaign engine is nevertheless a separate artifact and is not included
in this source pin. The pin includes fixed GP0.8.1 and GP0.8.0 forks/no-forks examples alongside
GP0.7.0/0.7.2 historical sessions. The December 3 refresh adds 816 binary/JSON
files containing 408 GP0.8.1 messages. Its consumed fuzz-proto subtree is identical
to example-introduction commit `15f206d7e79b3db5f70eea6512766bf7aed665fb`.
Later changes concern archive tooling and third-party target/report maintenance;
they establish no new protocol semantics. The refreshed schema and documentation admit ancestry up to the
selected profile limit of 24 Tiny, 600 Fuzz or 14,400 Full records. Minifuzz remains
byte-identical. The workflow refresh uses the current seed/trace CLI flags and
canonical repository name. Selected CLI files have refreshed hashes. The obsolete upstream `.gitmodules`,
crypto and PVM trace trees
were removed; no nested repository is initialized. Pinning the tooling does not
establish GP0.8 or current-gp-next campaign success (see [wire qualification](jam-fuzzer-wire.md)).
Upstream requires a matching jam-types-py release when decoding published sessions;
we do not replay these sessions through mismatched Python types or silently advance
the separately pinned live-driver dependencies.

Current-profile generated replays launch the pristine minifuzz script through
`tests/jam_minifuzz_current.py` with separately pinned `jam-types-py` 0.8.1.
The pinned codec at `8c89109cd1ae685508601816c3c6491cfd0f2611` supplies parent-free
C.2 assurances directly. The launcher verifies the upstream script's hash before
execution. Tiny and Full records use the actual profile geometry. Dependency sources,
pins and the upstream script retain their exact bytes. Requests and replies are
compared byte-for-byte with the independently calculated current-format plan.
GP 0.8.0 sessions retain their original schema in a separate import environment.
See [minifuzz schema selection](jam-minifuzz.md#schema-releases).

Standard make sources/setup/check-python provisioning initializes the new
submodule through tools/setup_submodules.py. A shallow blob-filtered checkout
materializes root documents, fuzz-proto and scripts. It leaves multi-gigabyte
historical fuzz-reports absent and does not initialize upstream's independent
nested test-vectors repository. This preserves Ragnarök's existing vector pin.
No upstream installer, workflow or target binary executes during source setup.

Setup selects the recorded index gitlink rather than following main, preserves
a warm focused checkout, supports deinitialization/reinitialization and refuses
local source edits before moving any selected source. Local Git regression
fixtures cover these properties without using the network. Exact checkout,
source hashes, configured URL and indexed pin are also checked directly.
For focused provisioning, run:

    python3 tools/setup_submodules.py vendor/jam-conformance
    PYTHONPATH=tools:tests python3 -m unittest test_jam_conformance_pin test_setup_submodules

This increment establishes the reproducible input for the planned JAM campaign
target/CI integration. It does not add a campaign pass or a placeholder Fuzz job.
This tooling layer changes no Gray Paper, VRF or historical fixture semantics.
Protocol vector qualification is recorded separately; see [its qualification](vector-gp539-upgrade.md).

The coordinated December 3 source and codec qualification, including a bounded
external report assessment, is recorded in [GP0.8.1 qualification](jam-fuzzer-081-qualification.md).
