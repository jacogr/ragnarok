# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

## Explicit startup policies and real candidate failures distinguish consensus Error replies from local faults.

import std/[assertions, envvars, syncio]
import ../../support/[fuzz_backend_context, accumulation_current_chain_context, current_consecutive_context]
import ../../support/[fuzz_fork_context, fuzz_full_replay_context]
import ../../support/[fuzz_ancestry_context, fuzz_protocol_context]
import ../../../src/app/chain
import ../../../src/app/fuzz/[target as fuzz_target, backend as fuzz_backend,
    rejection as fuzz_rejection]
import ../../../src/app/candidate
import ../../../src/app/fuzz/policy as fuzz_policy
import ../../../src/app/current/download/policy as current_download_policy
import ../../../src/codec/[bounded, header, report_owned, block_codec, tickets]
import ../../../src/codec/work/digest as work_digest
import ../../../src/state/store
import ../../../src/state/fuzz/[protocol as fuzz_protocol, ancestry as fuzz_ancestry]
import ../../../src/state/report/admission as report_admission
import ../../../src/state/accumulation/queue as accumulation_queue
import ../../../src/state/report/anchors as report_anchors
import ../../../src/state/guarantors
import ../../../src/state/accumulation/round as accumulation_round
import ../../../src/state/accumulation/current/[completion as accumulation_current_completion,
    update as accumulation_current_update, chain as accumulation_current_chain]
import ../../../src/chain/[provider, genesis, parameters, presets]

proc main() {.raises.} =
  ## Pure startup selection opens no listeners and cannot derive Parameters from seed bytes.
  for preset in [ChainPreset.Tiny, ChainPreset.Full, ChainPreset.Fuzz]:
    # Every advertised environment-only profile has a complete native default policy derived from the central tuple.
    let policy = fuzzPresetPolicy(preset)
    assert policy.error == CurrentDownloadPolicyError.None
    let name = if preset == ChainPreset.Tiny: "tiny" elif preset ==
        ChainPreset.Full: "full" else: "fuzz"
    let environment = FuzzEnvironment(enabled: true, spec: name, dataPath: "/tmp/fuzz-default",
        socketPath: "/tmp/fuzz-default/target.sock")
    let prepared = prepareFuzzTarget(environment, presetParameters(preset).value,
        policy.value.candidate,
      ElementLimit(1000), ByteLimit(4194304))
    assert prepared.error == FuzzTargetError.None
    let wire = prepared.value.backend.wire
    let maximum = if preset == ChainPreset.Tiny: 24 elif preset == ChainPreset.Fuzz: 600 else: 14400
    let seed = ancestryHeader(HeaderSlot(maximum+1), FuzzHeaderHash(ancestryWord(255)),
        PriorStateRoot(ancestryWord(17)))
    let state = decodeFuzzMessage(@[5'u8, 0], wire).value.fuzzState.value
    var members = newSeq[FuzzAncestor](maximum)
    for index in 0..<members.len:
      # Full-width unique hashes and ascending slots exercise the real startup/capture boundary.
      var hash = default(array[32, byte])
      hash[0] = byte(index and 255)
      hash[1] = byte(index shr 8)
      members[index] = FuzzAncestor(slot: HeaderSlot(index), hash: FuzzHeaderHash(hash))
    var backend = initFuzzBackend(prepared.value.backend).value
    assert backend.executeFuzz(fuzzInitialize(seed, state, members, wire)).error ==
        FuzzBackendError.None
    assert backend.fuzzBackendHeader.error == FuzzBackendError.None
    assert backend.executeFuzz(fuzzGetState(seed, wire)).value.fuzzState.value.commitment.entries == 0
    let maximumTickets = if preset == ChainPreset.Tiny: 3 elif preset ==
        ChainPreset.Fuzz: 4 else: 16
    for count in [maximumTickets, maximumTickets+1]:
      # The upstream Python BoundedVec is structural only; the actual native profile must enforce ticket counts.
      var head = newSeq[byte](seed.headerInfo.value.consumed)
      assert seed.encodeOwnedHeader(head).error == HeaderError.None
      var packet = @[3'u8]
      for octet in head: packet.add(octet)
      packet.add(byte(count))
      for index in 0..<count*785: packet.add(0) # Each opaque attempt/proof record has its exact canonical width.
      for index in 0..<6: packet.add(0) # Remaining extrinsic vectors are independently empty.
      let decoded = decodeFuzzMessage(packet, wire)
      if count == maximumTickets:
        # Structural capture verifies extent and count, without claiming validity of these opaque zero proofs.
        assert decoded.error == FuzzError.None
      else:
        assert decoded.error == FuzzError.BlockFailure # The profile ceiling refuses before execution or allocation-sized growth.
    if preset == ChainPreset.Tiny:
      # An owner decoded under wider caller policy cannot bypass the backend's trusted Tiny cap or publish a seed.
      var wider = wire
      wider.profile = FuzzProfile.Full
      members.add(FuzzAncestor(slot: HeaderSlot(24), hash: FuzzHeaderHash(ancestryWord(254))))
      var isolated = initFuzzBackend(prepared.value.backend).value
      let refused = isolated.executeFuzz(fuzzInitialize(seed, state, members, wider))
      assert refused.error == FuzzBackendError.AncestryFailure
      assert refused.ancestryFailure == FuzzAncestryError.LimitExceeded
      assert isolated.fuzzBackendHeader.error == FuzzBackendError.MissingSeed
      assert isolated.executeFuzz(fuzzInitialize(seed, state, [], wire)).error ==
          FuzzBackendError.None
  let supplied = fuzzBackendTestConfig()
  let environment = FuzzEnvironment(enabled: true, spec: "tiny", dataPath: "/tmp/private-fuzz",
      socketPath: "/tmp/private-fuzz/target.sock")
  # Explicit flags replace only selected fields; the caller's captured environment remains immutable.
  var resolved = default(FuzzEnvironment)
  assert resolveFuzzEnvironment(environment, @[], resolved)
  assert resolved.spec == environment.spec and resolved.dataPath == environment.dataPath
  assert resolved.socketPath == environment.socketPath and resolved.enabled
  assert resolveFuzzEnvironment(environment, @["--fuzz-spec", "full", "--fuzz-log-level", "debug"], resolved)
  assert resolved.spec == "full" and resolved.logLevel == "debug"
  assert resolved.dataPath == environment.dataPath and environment.spec == "tiny"
  assert resolveFuzzEnvironment(environment, @["--fuzz-data-path", "/tmp/other",
    "--fuzz-sock-path", "/tmp/other.sock"], resolved)
  assert resolved.dataPath == "/tmp/other" and resolved.socketPath == "/tmp/other.sock"
  for malformed in [@["--fuzz-spec"], @["--unknown", "value"], @["--fuzz-spec", ""]]:
    assert not resolveFuzzEnvironment(environment, malformed, resolved)
    assert not resolved.enabled and resolved.spec.len == 0
  let absent = default(FuzzTargetResult)
  assert absent.error == FuzzTargetError.Uninitialized
  let prepared = prepareFuzzTarget(environment, supplied.parameters, supplied.candidate,
      ElementLimit(1000), ByteLimit(1000000))
  assert prepared.error == FuzzTargetError.None
  assert prepared.value.socket.peer.features == 3
  assert prepared.value.socket.peer.jam.minor == 8
  var changed = environment
  changed.enabled = false
  assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
      ByteLimit(1)).error == FuzzTargetError.MissingEnvironment
  for which in 0..<3:
    changed = environment
    case which
    of 0: changed.spec = "" # All standard mandatory variables must be explicitly present.
    of 1: changed.dataPath = ""
    else: changed.socketPath = ""
    assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
        ByteLimit(1)).error == FuzzTargetError.MissingEnvironment
  changed = environment
  changed.spec = "unknown"
  assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
      ByteLimit(1)).error == FuzzTargetError.InvalidSpec
  changed.spec = "full"
  assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
      ByteLimit(1)).error == FuzzTargetError.ProfileMismatch
  changed = environment
  changed.logLevel = "verbose"
  assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
      ByteLimit(1)).error == FuzzTargetError.InvalidLogLevel
  for path in ["relative", "/tmp/hidden\0suffix", "/tmp/line\nnext"]:
    changed = environment
    changed.socketPath = path
    assert prepareFuzzTarget(changed, supplied.parameters, supplied.candidate, ElementLimit(1),
        ByteLimit(1)).error == FuzzTargetError.InvalidPath
  assert prepareFuzzTarget(environment, supplied.parameters, supplied.candidate, ElementLimit(
      1000001), ByteLimit(1)).error == FuzzTargetError.InvalidBudget
  assert prepareFuzzTarget(environment, supplied.parameters, supplied.candidate, ElementLimit(1),
      ByteLimit(67108865)).error == FuzzTargetError.InvalidBudget
  block fuzzNetworkPreset:
    # Independently specified target tuple selects the fuzz geometry before any socket or seed exists.
    let raw = decodeParametersHex("0a00000000000000010000000000000064000000000000005500840300003c000000c029cd0200000000c0d0010e00000000807c814a00000000c070273400000000080010000800040058020000080006005000050080000500000003008070d20000093d00000c000000c0000080000000000c000032000000").value
    let policy = fuzzNetworkReplayConfig().candidate
    var selected = environment
    selected.spec = "fuzz"
    assert prepareFuzzTarget(selected, raw, policy, ElementLimit(1000), ByteLimit(4194304)).error ==
        FuzzTargetError.None
    let canonical = presetParameters(ChainPreset.Fuzz).value
    assert canonical.encodeParameters == raw.encodeParameters
    assert uint64(raw.expungePeriod) == 5400 and uint64(canonical.expungePeriod) == 900
    assert not sameParameterProfile(raw, canonical)
    assert not raw.hasExplicitExpungePeriod
    let startup = prepareFuzzTarget(selected, raw, policy, ElementLimit(1000), ByteLimit(4194304))
    assert sameParameterProfile(startup.value.backend.parameters, canonical)
    assert uint64(presetParameters(ChainPreset.Tiny).value.expungePeriod) == 4824
    assert uint64(presetParameters(ChainPreset.Full).value.expungePeriod) == 19200
    const widths = [8, 8, 8, 2, 4, 4, 8, 8, 8, 8, 2, 2, 2, 2, 4, 2, 2, 2, 2, 2, 2, 4, 4, 4, 4, 4, 4, 4, 4]
    var offset = 0
    for field in low(Parameter)..high(Parameter):
      # Every individual field mismatch, including unchanged Full constants, must fail startup.
      var bytes = encodeParameters(raw)
      bytes[offset] = bytes[offset] xor 1
      let altered = decodeParameters(bytes)
      if altered.ok:
        assert prepareFuzzTarget(selected, altered.value, policy, ElementLimit(1000), ByteLimit(
            4194304)).error == FuzzTargetError.ProfileMismatch
      offset += widths[ord(field)]
    var wrong = policy
    wrong.reporting.admission.frame.ticketLimit = TicketLimit(3)
    assert prepareFuzzTarget(selected, raw, wrong, ElementLimit(1000), ByteLimit(4194304)).error ==
        FuzzTargetError.ProfileMismatch
    for which in 0..<4:
      # Legacy Full consensus limits must be refused even when the frame and complete fetch tuple match.
      var inconsistent = policy
      case which
      of 0: inconsistent.reporting.reports.anchors.lookupAge = LookupAge(14400)
      of 1: inconsistent.reporting.reports.credentials.assignments.rotationSlots = GuarantorRotationSlots(10)
      of 2: inconsistent.reporting.safrole.tailStart = EpochSlots(500)
      else: inconsistent.round.blockGas = Gas(3500000000'u64)
      assert prepareFuzzTarget(selected, raw, inconsistent, ElementLimit(1000), ByteLimit(
          4194304)).error == FuzzTargetError.ProfileMismatch
  let noCandidate = default(CurrentCandidateResult)
  assert not consensusFuzzRejection(noCandidate)
  let raw = readFile(getEnv("RAGNAROK_STATE_REPORT"))
  var report = newSeq[byte](raw.len)
  for index, octet in raw: report[index] = byte(octet) # Unchanged frozen report seeds a genuinely authenticated test parent.
  let context = currentChainFixture(decodeOwnedReport(report, 2).value, ticket = true,
      completeState = true)
  let ordinary = genesisView(context.parent)
  let isolated = fuzzSeedView(context.parent)
  assert not ordinary.fuzzOnly and isolated.fuzzOnly
  assert not sameChainView(ordinary, isolated)
  assert isolated.finalizeView(context.parent.value.blockHash).value.fuzzOnly
  let policy = supplied.candidate.reporting.reports.ancestors
  let ancestry = captureFuzzAncestry(context.parent.value.header, [], FuzzAncestryLimits(
    header: policy.header, records: policy.headers, bytes: policy.maxBytes)).value
  let staged = context.source.currentChainAdmission.reportBlockStage.value
  let reports = completeFuzzBlockReports(prepareBlockReports(staged,
    supplied.candidate.reporting.reports).value, ancestry)
  assert reports.error == ReportAdmissionError.None and reports.value.requiresFuzzView
  let queue = planBlockAccumulationQueue(reports.value, supplied.candidate.queue).value
  let round = planBlockInitialAccumulation(queue, supplied.candidate.round).value
  let composed = runCurrentAccumulationCompletion(round, supplied.parameters,
      supplied.candidate.completion)
  assert composed.error == CurrentAccumulationCompletionError.None
  var state = forkStateStore(context.parent.value.stateSnapshot).value
  var view = ordinary
  let refused = applyCurrentAccumulationChain(state, view, composed.value,
      supplied.candidate.headerBytes)
  assert refused.error == CurrentAccumulationChainError.ProfileMismatch
  assert sameChainView(view, ordinary)
  var fuzzChain = initApplicationChain(isolated).value
  let fuzzUpdate = fuzzChain.prepareAccumulation(composed.value, supplied.candidate.headerBytes)
  assert fuzzUpdate.error == CurrentChainPreparationError.None
  let production = initApplicationChain(ordinary).value
  assert not production.canInstallPrepared(fuzzUpdate.value)
  fuzzChain.installPrepared(fuzzUpdate.value)
  assert fuzzChain.chainView.fuzzOnly
  let initialize = fuzzInitialize(context.parent.value.header, context.parent.value.stateSnapshot)
  let child = currentEmptyChild(context.parent.value)
  var wire = newSeq[byte](child.blockInfo.value.consumed)
  assert child.encodeOwnedBlock(wire).error == FrameError.None
  for offset in [32, 296]:
    var changed = wire
    changed[offset] = changed[offset] xor 1 # Prior-state commitment and final seal byte are actual protocol-invalid mutations.
    let invalid = decodeBlock(changed, supplied.wire.frame)
    assert invalid.error == FrameError.None
    var backend = initFuzzBackend(supplied).value
    assert backend.executeFuzz(initialize).error == FuzzBackendError.None
    let failure = backend.executeFuzz(fuzzImport(invalid.value.owner))
    assert failure.error == FuzzBackendError.CandidateFailure
    assert consensusFuzzRejection(failure.candidateFailure)
  var linear = initFuzzBackend(supplied).value
  assert linear.executeFuzz(initialize).error == FuzzBackendError.None
  assert linear.executeFuzz(fuzzImport(child)).error == FuzzBackendError.None
  let sibling = fuzzSiblingChild(context.parent.value, AuthorIndex(1))
  let disabled = linear.executeFuzz(fuzzImport(sibling))
  assert disabled.error == FuzzBackendError.CandidateFailure
  assert consensusFuzzRejection(disabled.candidateFailure) # A zero fork window cannot admit siblings in a non-negotiated session.
  var limited = supplied
  limited.candidate.reporting.admission.maxParentHeaderBytes = ByteLimit(1)
  var backend = initFuzzBackend(limited).value
  assert backend.executeFuzz(initialize).error == FuzzBackendError.None
  let failure = backend.executeFuzz(fuzzImport(child))
  assert failure.error == FuzzBackendError.CandidateFailure
  assert not consensusFuzzRejection(failure.candidateFailure) # The exact same valid child exceeds caller policy; it must close locally.
  echo "PASS JAM fuzzer target: explicit startup and genuine consensus-versus-local failures"
try:
  main() # Missing fixtures or runtime/backend errors fail the complete native test.
except:
  quit(2)
