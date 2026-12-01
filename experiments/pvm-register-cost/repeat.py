# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Re-time the exact retained x86 images with A/A and both A/B starting orders; never rebuild."""
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess

from native_checks import NativeChecks
from pvm_ci_performance import execution_environment, parse_application
from pvm_native_samples import validate_native_sample_totals
from pvm_native_ci import host_identity
from pvm_instruction_profile import calibrate_scope, collect, profile_counts, validate_return_dump_identity
from pvm_x86_jit_profile import selected_symbol

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OUT = ROOT/'build/pvm-register-repeat'
OUT.mkdir(parents=True, exist_ok=True)
FIXTURES = OUT/'fixtures'
ORIGINAL = ROOT/'build/register-original/pvm-register-cost'
original = json.loads((ORIGINAL/'paired.json').read_text())
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
assert head == original['feature'] == os.environ['PVM_TARGET_REVISION']
manifest = json.loads((HERE/'fixture-hashes.json').read_text())
assert manifest == original['fixtures']
for name, seal in manifest.items():
    # Reconstruct the original frozen files; clocks never include fixture preparation.
    if name.endswith('.wad'):
        data = (ROOT/'vendor/polkavm/examples/doom/roms/doom1.wad').read_bytes()
    else:
        data = gzip.decompress((HERE/'fixtures'/(name+'.gz')).read_bytes())
    assert sha256(data).hexdigest() == seal
    target = FIXTURES/name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
report = dict(head=head, host=host_identity(), original_controller=original['controller_sha256'], original_run=46647932014, original_report_sha256=sha256((ORIGINAL/'paired.json').read_bytes()).hexdigest(),
              controller_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), images={}, cases={})
for role in ('lower', 'candidate'):
    for driver in ('sieve', 'doom'):
        name = role+'-'+driver
        data = (ORIGINAL/name).read_bytes()
        seal = sha256(data).hexdigest()
        assert seal == original['builds'][name]['sha256']
        target = OUT/name
        shutil.copyfile(ORIGINAL/name, target)
        target.chmod(0o755)
        report['images'][name] = seal
report['original_cpu_match'] = report['host']['cpu_details'] == original['host']['cpu_details']
# All paired processes share this actual VM; a different original model cannot refute its CPU-specific cost.
print('ORIGINAL_CPU_MATCH', report['original_cpu_match'], report['host']['cpu_details'], flush=True)
checks = NativeChecks(OUT)


def invocation(case):
    """Keep every full-call/output and native-activity contract equal to the original experiment."""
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


for cohort in ('aa', 'ab', 'ba'):
    for case in ('pinky', 'sieve', 'tick'):
        driver, size, extra, env = invocation(case)
        pairs = []
        for pair in range(11):
            rows = {}
            # A/A runs both labels through the exact same baseline file and argv path.
            order = ('candidate', 'lower') if (pair % 2 == 0) != (cohort == 'ba') else ('lower', 'candidate')
            for role in order:
                image = 'lower' if cohort == 'aa' else role
                run = checks.command([OUT/(image+'-'+driver)], f'{cohort}-{case}-{pair}-{role}', environment=env, timeout=360)
                if run['exit_code']:
                    raise RuntimeError(run['output'][-5000:])
                parsed = parse_application(run['output'], 'jit', case, size, *extra, require_full=True)
                assert parsed['policy']['actual'] == 'jit'
                if case != 'tick':
                    work = validate_native_sample_totals(parsed['diagnostics']['scope_observations'], parsed['native'], 'jit', 'guest-process')['samples']
                    expected = original['profiles'][image]['work'][0] if case == 'pinky' else dict(calls=1, operations=104999982, branches=1, headers=1)
                    for index in range(5, 13):
                        assert {k:work[index][k]-work[index-1][k] for k in expected} == expected
                rows[role] = parsed
            pairs.append(rows)
        metrics = {}
        for phase in ('cold', 'warm'):
            for clock in ('cpu_ns', 'wall_ns'):
                def value(row):
                    samples = row['invocation']['samples']
                    assert len(samples) == 13
                    return samples[0][clock] if phase == 'cold' else median(r[clock] for r in samples[5:])
                deltas = [value(r['candidate'])/value(r['lower'])-1 for r in pairs]
                absolute = [value(r['candidate'])-value(r['lower']) for r in pairs]
                metrics[phase+'_'+clock] = dict(percent=100*median(deltas), delta_ms=median(absolute)/1000000,
                                               faster=sum(x < 0 for x in deltas), pairs=deltas)
        report['cases'][cohort+'-'+case] = dict(pairs=pairs, summary=metrics)
        (OUT/'repeat.json').write_text(json.dumps(report, indent=2))
        print(cohort, case, json.dumps(metrics), flush=True)

# Profiles use those same uninstrumented Sieve images. Their clocks are discarded.
calibration = dict(builds=[], controls=[])
calibrate_scope(checks, calibration)
report['calibration'] = calibration
ordinary = checks.command


def profiled_command(args, name, **kwargs):
    if args[:2] == ['valgrind', '--tool=callgrind']:
        args = [args[0], '--fair-sched=yes', '--scheduling-quantum=1000', *args[1:]]
    return ordinary(args, name, **kwargs)


checks.command = profiled_command
_, _, _, env = invocation('sieve')
report['profiles'] = {}
for role in ('lower', 'candidate'):
    binary = OUT/(role+'-sieve')
    symbols = ordinary(['nm', '--defined-only', binary], role+'-symbols')
    scope = selected_symbol(symbols['output'], 'runPreparedKernel')
    raw, last = collect(checks, binary, 'profile-'+role, scope, env, 900, dump_symbols=(scope,), executions=13)
    assert raw['exit_code'] == 0, raw['output'][-5000:]
    validate_return_dump_identity(last.with_name('profile-'+role+'.callgrind'), 13, scope, binary)
    parsed = parse_application(raw['output'], 'jit', 'sieve', 10000000, require_full=True)
    work = validate_native_sample_totals(parsed['diagnostics']['scope_observations'], parsed['native'], 'jit', 'guest-process')['samples']
    expected = dict(calls=1, operations=104999982, branches=1, headers=1)
    for index in range(5, 13):
        assert {k:work[index][k]-work[index-1][k] for k in expected} == expected
    report['profiles'][role] = dict(events=profile_counts(last.read_text()), scope=scope, sha256=sha256(binary.read_bytes()).hexdigest())
    (OUT/'repeat.json').write_text(json.dumps(report, indent=2))
    print('PROFILE', role, report['profiles'][role], flush=True)
report['instruction_change_pct'] = 100*(report['profiles']['candidate']['events']['Ir']/report['profiles']['lower']['events']['Ir']-1)
(OUT/'repeat.json').write_text(json.dumps(report, indent=2))
