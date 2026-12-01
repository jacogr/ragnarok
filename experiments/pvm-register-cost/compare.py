# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Same-runner master/lower/tip normal-image comparisons and calibrated exact-image final-call profiles."""
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys

from native_checks import NativeChecks
from setup_nimony import installed, cache_directory
from pvm_ci_performance import execution_environment, parse_application
from pvm_jit_platform import native_defines
from pvm_native_samples import validate_native_sample_totals
from pvm_instruction_profile import calibrate_scope, collect, profile_counts
from pvm_x86_jit_profile import selected_symbol
from pvm_native_ci import host_identity

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OUT = ROOT/'build/pvm-register-cost'
OUT.mkdir(parents=True, exist_ok=True)
FIXTURES = OUT/'fixtures'
MASTER = os.environ['PVM_BASE_REVISION']
LOWER = os.environ['PVM_LOWER_REVISION']
FEATURE = os.environ['PVM_TARGET_REVISION']
revisions = dict(master=MASTER, lower=LOWER, candidate=FEATURE)
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == FEATURE
changed = subprocess.check_output(['git', 'diff', '--name-only', MASTER, FEATURE, '--', 'src/pvm'], text=True).splitlines()
assert changed and all(name.startswith('src/pvm/') and name.endswith('.nim') for name in changed)
original = {name:(ROOT/name).read_bytes() for name in changed}
report = dict(master=MASTER, lower=LOWER, feature=FEATURE, host=host_identity(),
              builds={}, cases={}, profiles={}, patches={})
for name, first, last in (('feature',MASTER,FEATURE), ('lower',MASTER,LOWER), ('upper',LOWER,FEATURE)):
    # Retain exact complete patches for both independent layers and their composition.
    patch = subprocess.check_output(['git', 'diff', '--full-index', first, last])
    (OUT/(name+'.patch')).write_bytes(patch)
    report['patches'][name] = sha256(patch).hexdigest()
manifest = json.loads((HERE/'fixture-hashes.json').read_text())
for name, seal in manifest.items():
    # Construct only frozen checked inputs before compiling or starting clocks.
    data = (ROOT/'vendor/polkavm/examples/doom/roms/doom1.wad').read_bytes() if name.endswith('.wad') else gzip.decompress((HERE/'fixtures'/(name+'.gz')).read_bytes())
    assert sha256(data).hexdigest() == seal
    target = FIXTURES/name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
report['fixtures'] = manifest
compiler, _ = installed()
report['compiler_sha256'] = sha256(compiler.read_bytes()).hexdigest()
report['clang'] = subprocess.check_output(['clang', '--version'], text=True)
report['controller_sha256'] = sha256(Path(__file__).read_bytes()).hexdigest()
folder = ROOT/'build/tests/pvm-performance'
folder.mkdir(parents=True, exist_ok=True)
checks = NativeChecks(OUT)
native = NativeChecks(folder)
try:
    for role, revision in revisions.items():
        # All three roles use identical source/cache/generated-C/output paths and a fresh cache.
        for name in changed:
            (ROOT/name).write_bytes(subprocess.check_output(['git', 'show', revision+':'+name]))
        for driver, label in (('sieve','current-guest'), ('doom','current-doom')):
            source = ROOT/'tests/performance'/('pvm_'+driver+'.nim')
            cache = cache_directory(compiler, folder, label)
            assert cache.resolve().is_relative_to(folder.resolve())
            if cache.exists():
                shutil.rmtree(cache)
            row, binary = native.build(compiler, source, label,
                defines=(*native_defines(), 'pvmArm64JitOwnerReceipt'),
                cflags=('-I'+str(source.parent), '-I'+str(ROOT/'native/pvm_jit')),
                environment=execution_environment(), timeout=360)
            if row['exit_code']:
                raise RuntimeError(row['output'][-5000:])
            archive = OUT/(role+'-'+driver)
            shutil.copy2(binary, archive)
            shutil.copyfile(ROOT/row['log'], OUT/(role+'-'+driver+'-build.log'))
            report['builds'][role+'-'+driver] = dict(command=row['command'], sha256=sha256(archive.read_bytes()).hexdigest())
            print('BUILT', role, driver, flush=True)
finally:
    for name, data in original.items():
        (ROOT/name).write_bytes(data)
report['source_seals'] = {str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest()
    for base in ('src','native/pvm_jit','tests/performance','tests/support','spec')
    for p in (ROOT/base).rglob('*') if p.is_file()}


def invocation(case):
    """Use thirteen complete checked calls with the original canonical frozen-result contracts."""
    if case == 'tick':
        p = FIXTURES/'doom'
        return 'doom', 1, [(p/'tick.events').stat().st_size], execution_environment(
            RAGNAROK_PVM_BACKEND='jit', RAGNAROK_PVM_PERFORMANCE='1',
            RAGNAROK_PVM_DOOM_PHASE='tick', RAGNAROK_PVM_DOOM_PRICING='prepared',
            RAGNAROK_PVM_DOOM_PREPARATION='1', RAGNAROK_PVM_DOOM_TIMING='1',
            RAGNAROK_PVM_DOOM_ASSERT='0', RAGNAROK_PVM_LOCAL_ONECALL='0',
            RAGNAROK_PVM_DOOM_INPUT=p, RAGNAROK_PVM_DOOM_LIFECYCLE='0',
            RAGNAROK_PVM_DOOM_ROM=p/'doom1.wad')
    size = 10000000 if case == 'sieve' else 1
    p = FIXTURES/case
    env = execution_environment(RAGNAROK_PVM_BACKEND='jit', RAGNAROK_PVM_PERFORMANCE='1',
        RAGNAROK_PVM_GUEST=case, RAGNAROK_PVM_PRICING='prepared',
        RAGNAROK_PVM_SIEVE_SAMPLES='13', RAGNAROK_PVM_SIEVE_CLOCK='1',
        RAGNAROK_PVM_SIEVE_INPUT=p/f'input-{size}.bin',
        RAGNAROK_PVM_SIEVE_EXPECTED=p/f'expected-{size}.bin')
    if case == 'sieve':
        env['RAGNAROK_PVM_SIEVE_ARTIFACT'] = str(ROOT/'tests/fixtures/pvm-sieve/sieve.polkavm')
    return 'sieve', size, [], env


def work(parsed):
    """Require settled nontrivial native execution and retain each role's actual credited activity."""
    rows = validate_native_sample_totals(parsed['diagnostics']['scope_observations'], parsed['native'], 'jit', 'guest-process')['samples']
    return [{key:rows[i][key]-rows[i-1][key] for key in ('calls','operations','branches','headers')}
            for i in range(5,13)]


settled = {}
orders = (('master','lower','candidate'), ('candidate','lower','master'),
          ('lower','candidate','master'), ('master','candidate','lower'),
          ('candidate','master','lower'), ('lower','master','candidate'))
comparisons = dict(incremental=('lower','candidate'), combined=('master','candidate'), lower=('master','lower'))
for case in ('pinky','sieve','tick'):
    driver, size, extra, env = invocation(case)
    triplets = []
    for trial in range(11):
        rows = {}
        for role in orders[trial % len(orders)]:
            run = checks.command([OUT/(role+'-'+driver)], f'{case}-{trial}-{role}', environment=env, timeout=360)
            if run['exit_code']:
                raise RuntimeError(run['output'][-5000:])
            parsed = parse_application(run['output'], 'jit', case, size, *extra, require_full=True)
            assert parsed['policy']['actual'] == 'jit' and len(parsed['invocation']['samples']) == 13
            if case != 'tick':
                activity = work(parsed)
                assert len(activity) == 8 and all(row == activity[0] and row['operations'] > 0 for row in activity)
                if case == 'sieve':
                    assert activity[0] == dict(calls=1, operations=104999982, branches=1, headers=1)
                else:
                    assert activity[0]['operations'] > 1000000
                    if role != 'candidate':
                        assert activity[0] == dict(calls=195424, operations=29842471, branches=176454, headers=0)
                if (case,role) in settled:
                    assert activity[0] == settled[case,role]
                settled[case,role] = activity[0]
            rows[role] = parsed
        triplets.append(rows)
    metrics = {}
    for comparison, (before,after) in comparisons.items():
        values = {}
        for phase in ('cold','warm'):
            for clock in ('cpu_ns','wall_ns'):
                def value(parsed):
                    """The cold call and last eight complete calls preserve the original scope."""
                    calls = parsed['invocation']['samples']
                    return calls[0][clock] if phase == 'cold' else median(row[clock] for row in calls[5:])
                changes = [value(rows[after])/value(rows[before])-1 for rows in triplets]
                absolute = [value(rows[after])-value(rows[before]) for rows in triplets]
                values[phase+'_'+clock] = dict(percent=100*median(changes), delta_ms=median(absolute)/1000000,
                    faster=sum(delta < 0 for delta in changes), pairs=changes)
        metrics[comparison] = values
    report['cases'][case] = dict(triplets=triplets, summary=metrics)
    (OUT/'paired.json').write_text(json.dumps(report,indent=2))
    print('TIMING', case, json.dumps(metrics), flush=True)
calibration = dict(builds=[], controls=[])
calibrate_scope(checks, calibration)
report['calibration'] = calibration
ordinary = checks.command


def command(args, name, **kwargs):
    """Keep the compiler/owner thread scheduled under Callgrind; discard all instrumented clocks."""
    if args[:2] == ['valgrind','--tool=callgrind']:
        args = [args[0], '--fair-sched=yes', '--scheduling-quantum=1000', *args[1:]]
    return ordinary(args, name, **kwargs)


checks.command = command
_, _, _, env = invocation('pinky')
for role in revisions:
    binary = OUT/(role+'-sieve')
    symbols = ordinary(['nm','--defined-only',binary], role+'-symbols')
    scope = selected_symbol(symbols['output'], 'runPreparedKernel')
    raw, last = collect(checks, binary, 'profile-'+role, scope, env, 900, dump_symbols=(scope,), executions=13)
    if raw['exit_code']:
        raise RuntimeError(raw['output'][-5000:])
    parsed = parse_application(raw['output'], 'jit', 'pinky', 1, require_full=True)
    activity = work(parsed)
    assert all(row == settled['pinky',role] for row in activity)
    report['profiles'][role] = dict(events=profile_counts(last.read_text()), work=activity,
                                     sha256=sha256(binary.read_bytes()).hexdigest())
report['instruction_change_pct'] = {name:100*(report['profiles'][after]['events']['Ir']/report['profiles'][before]['events']['Ir']-1)
    for name,(before,after) in comparisons.items()}
report['tool_seals'] = {str(Path(m.__file__).resolve().relative_to(ROOT)):sha256(Path(m.__file__).read_bytes()).hexdigest()
    for m in tuple(sys.modules.values()) if getattr(m,'__file__',None) and Path(m.__file__).suffix == '.py'
    and Path(m.__file__).resolve().is_relative_to(ROOT/'tools')}
(OUT/'paired.json').write_text(json.dumps(report,indent=2))
print('INSTRUCTIONS', report['instruction_change_pct'], flush=True)
