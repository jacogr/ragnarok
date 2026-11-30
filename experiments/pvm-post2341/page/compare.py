#!/usr/bin/env python3
# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Compare exact Linux builds in one runner with fixed checked fixtures and alternating order."""

from hashlib import sha256
import gzip
import json
from pathlib import Path
import platform
import os
import re
from statistics import median
import subprocess
import shutil
import native_checks as checks_module
from pvm_native_ci import host_identity

from native_checks import NativeChecks
from pvm_instruction_profile import calibrate_scope, collect, profile_counts
from pvm_x86_jit_profile import selected_symbol
from cache_counters import instrument
from pvm_ci_performance import execution_environment, parse_application
from pvm_jit_platform import native_defines
from pvm_native_samples import validate_native_sample_totals
from setup_nimony import installed, cache_directory

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent.parent
OUT = ROOT/'build/pvm-page-final'
FIXTURES = OUT/'fixtures'
MASTER = '0d6d21824c97fafdd2b24d6b8074a9cfe8abf59c'
FILES = (
    'src/pvm/internal/arm64_fusion.nim',
    'src/pvm/internal/x86_fusion.nim',
    'tests/support/pvm_static_fusion.nim',
)

ALL_FILES = ('docs/testing/infrastructure.md', 'src/pvm/internal/arm64_fusion.nim', 'src/pvm/internal/x86_fusion.nim', 'tests/support/pvm_static_fusion.nim', 'tests/test_native_linker.py', 'tests/test_pvm_canonical_doom_profile.py', 'tests/test_pvm_cold_profile.py', 'tests/test_pvm_current_guest_profile.py', 'tests/test_pvm_current_synthetic_profile.py', 'tests/test_storage_resource_validation.py', 'tools/build.py', 'tools/native_checks.py', 'tools/native_linker.py', 'tools/native_tests.py', 'tools/pvm_cold_profile.py', 'tools/pvm_current_guest_profile.py', 'tools/pvm_current_synthetic_profile.py', 'tools/pvm_x86_jit_profile.py', 'tools/storage_resource_validation.py')

ARCH = platform.machine()
ROLES = ('master','candidate')


def checked_command(args):
    """Stop on any preparatory failure before attempting to interpret timings."""
    return subprocess.check_output(args, cwd=ROOT)


def prepare():
    """Preserve exact fixture bytes from the checked public performance run."""
    hashes = json.loads((HERE/'fixture-hashes.json').read_text())
    for name, expected in hashes.items():
        path = FIXTURES/name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = ((ROOT/'vendor/polkavm/examples/doom/roms/doom1.wad').read_bytes()
                if name == 'doom/doom1.wad' else
                gzip.decompress((HERE/'fixtures'/(name+'.gz')).read_bytes()))
        if sha256(data).hexdigest() != expected:
            raise ValueError('Fixture hash differs: '+name)
        path.write_bytes(data)
    return hashes


def build_variants():
    """Use canonical common paths and each revision's actual default Linux linker policy."""
    compiler, _ = installed()
    folder = ROOT/'build/tests/pvm-performance'
    folder.mkdir(parents=True, exist_ok=True)
    native = NativeChecks(folder)
    defines = (*native_defines(), 'pvmArm64JitOwnerReceipt')
    sources = {name: (ROOT/name).read_bytes() for name in FILES}
    original_policy = checks_module.native_linker_flags
    images, evidence = {}, {}
    try:
        for role in ROLES:
            # Master predates the shared policy helper; this reproduces its exact old default.
            checks_module.native_linker_flags = (lambda: ['--passL:-fuse-ld=lld']) if role == 'master' else original_policy
            for name, data in sources.items():
                (ROOT/name).write_bytes(checked_command(['git','show',MASTER+':'+name])
                                        if role == 'master' else data)
            for driver in ('sieve','doom'):
                source = ROOT/'tests/performance'/('pvm_'+driver+'.nim')
                label = 'current-'+('guest' if driver == 'sieve' else 'doom')
                cache = cache_directory(compiler,folder,label)
                if not cache.resolve().is_relative_to(folder.resolve()):
                    raise ValueError('Private compiler cache escapes its owner')
                if cache.exists():
                    # No stale imports or role-dependent generated-C paths enter this comparison.
                    shutil.rmtree(cache)
                row, binary = native.build(compiler,source,label,defines=defines,
                    cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),
                    environment=execution_environment(),timeout=360)
                if row['exit_code']:
                    raise RuntimeError(row['output'][-6000:])
                archived = OUT/(role+'-'+driver)
                log = OUT/(role+'-'+driver+'-build.log')
                shutil.copy2(binary,archived)
                shutil.copyfile(ROOT/row['log'],log)
                images[role,driver] = archived
                evidence[role+'-'+driver] = dict(command=row['command'],
                    sha256=sha256(archived.read_bytes()).hexdigest(),log=str(log.relative_to(ROOT)))
    finally:
        # Only the private controller changes the baseline plan; normal production helpers are restored.
        checks_module.native_linker_flags = original_policy
        for name,data in sources.items():
            (ROOT/name).write_bytes(data)
    return images,evidence


def invocation(case, backend='jit'):
    """Keep all run-time options explicit and compare only the normal checked entry points."""
    if case == 'tick':
        doom = FIXTURES/'doom'
        args = dict(RAGNAROK_PVM_DOOM_PHASE='tick',RAGNAROK_PVM_DOOM_PRICING='prepared',
            RAGNAROK_PVM_DOOM_PREPARATION='1',RAGNAROK_PVM_DOOM_TIMING='1',
            RAGNAROK_PVM_DOOM_ASSERT='0',RAGNAROK_PVM_LOCAL_ONECALL='0',
            RAGNAROK_PVM_DOOM_INPUT=doom,RAGNAROK_PVM_DOOM_LIFECYCLE='0',
            RAGNAROK_PVM_DOOM_ROM=doom/'doom1.wad')
        return ('doom', 1, [(doom/'tick.events').stat().st_size],
                execution_environment(RAGNAROK_PVM_BACKEND=backend, RAGNAROK_PVM_PERFORMANCE='1',**args))
    size = 10000000 if case == 'sieve' else 1
    root = FIXTURES/case
    args = dict(RAGNAROK_PVM_GUEST=case,RAGNAROK_PVM_PRICING='prepared',
        RAGNAROK_PVM_SIEVE_SAMPLES='13', RAGNAROK_PVM_SIEVE_CLOCK='1',
        RAGNAROK_PVM_SIEVE_INPUT=root/f'input-{size}.bin',
        RAGNAROK_PVM_SIEVE_EXPECTED=root/f'expected-{size}.bin')
    if case == 'sieve':
        args['RAGNAROK_PVM_SIEVE_ARTIFACT'] = ROOT/'tests/fixtures/pvm-sieve/sieve.polkavm'
    return ('sieve', size, [],
            execution_environment(RAGNAROK_PVM_BACKEND=backend, RAGNAROK_PVM_PERFORMANCE='1',**args))


def measure(images, cases, backend):
    """Report per-pair medians and verify timed calls used the checked outputs and native policy."""
    suites = {}
    tools = NativeChecks(OUT)
    for case in cases:
        driver, size, extra, env = invocation(case, backend)
        pairs = []
        for pair in range(11):
            rows = {}
            for role in ROLES[::-1] if pair%2 else ROLES:
                run = tools.command([images[role,driver]], f'{backend}-{case}-{pair}-{role}', environment=env)
                if run['exit_code']:
                    raise RuntimeError(run['output'][-5000:])
                parsed = parse_application(run['output'],backend,case,size,*extra,require_full=True)
                timing = parsed['invocation']['samples']
                if parsed['policy']['actual'] != backend or len(timing) != 13:
                    raise ValueError('Invalid JIT workload')
                observed = []
                if driver == 'sieve' and backend == 'jit':
                    samples = validate_native_sample_totals(parsed['diagnostics']['scope_observations'],
                        parsed['native'],'jit','guest-process')['samples']
                    observed = [{key:samples[i][key]-samples[i-1][key] for key in ('calls','operations')}
                                for i in range(5,13)]
                    if any(row['operations'] == 0 for row in observed):
                        raise ValueError('Missing warm native execution')
                rows[role] = dict(cold=timing[0], warm=timing[5:], native=observed,
                                  total_native=parsed['native'])
            pairs.append(rows)
        suites[case] = pairs
    return suites


def summarize(suites):
    """Use median of paired ratios with the full spread, rather than mixing runner times."""
    summary = {}
    for case, pairs in suites.items():
        result = {}
        for phase in ('cold', 'warm'):
            for clock in ('cpu_ns', 'wall_ns'):
                def point(row):
                    """Choose one cold sample or the median of settled warm frames."""
                    return median(sample[clock] for sample in row['warm']) if phase == 'warm' else row['cold'][clock]
                deltas = [round(100*(point(pair['candidate'])/point(pair['master'])-1),3)
                          for pair in pairs]
                result[phase+'_'+clock] = dict(median=median(deltas), faster=sum(x<0 for x in deltas),
                                                pairs=deltas)
        summary[case] = result
    return summary


def native_work(raw):
    """Require the actual JIT policy and a checked result before admitting native sample deltas."""
    filtered = '\n'.join(line for line in raw.splitlines() if not line.startswith('PVM_CACHE,'))+'\n'
    parsed = parse_application(filtered,'jit','pinky',1,require_full=True)
    samples = validate_native_sample_totals(parsed['diagnostics']['scope_observations'],
        parsed['native'],'jit','guest-process')['samples']
    work = [{key: row[key]-samples[i-1][key] for key in ('calls','operations','branches','headers')}
            for i,row in enumerate(samples) if i >= 8]
    return dict(work=work, code=parsed['native']['code_bytes'])


def instruction_profiles(images):
    """Count settled checked scopes after proving their per-call native work still matches."""
    checks = NativeChecks(OUT)
    report = dict(builds=[], controls=[])
    calibrate_scope(checks, report)
    profiles = dict(calibration=report)
    _, _, _, env = invocation('pinky')
    ordinary = checks.command
    def command(args,name,**kwargs):
        """Keep the asynchronous worker schedulable under the instruction collector."""
        if args[:2] == ['valgrind','--tool=callgrind']:
            args = [args[0],'--fair-sched=yes','--scheduling-quantum=1000',*args[1:]]
        return ordinary(args,name,**kwargs)
    checks.command = command
    for role in ROLES:
        binary = images[role,'sieve']
        symbols = ordinary(['nm','--defined-only',binary],role+'-symbols')
        scope = selected_symbol(symbols['output'],'runPreparedKernel')
        raw, last = collect(checks,binary,'profile-'+role,scope,env,720,
                             dump_symbols=(scope,),executions=13)
        if raw['exit_code']:
            raise RuntimeError(raw['output'][-6000:])
        profile = dict(events=profile_counts(last.read_text()),native=native_work(raw['output']))
        if not all(row['calls']==207604 and row['operations']==29085521 for row in profile['native']['work']):
            raise ValueError('Profile did not settle to the measured native frame')
        profiles[role] = profile
    profiles['instruction_change_pct'] = 100*(profiles['candidate']['events']['Ir']/profiles['master']['events']['Ir']-1)
    print('Pinky instruction comparison',json.dumps(profiles),flush=True)
    (OUT/'instructions.json').write_text(json.dumps(profiles,indent=2)+'\n')
    return profiles


def cache_census():
    """Build private counters separately from all timing and instruction comparison binaries."""
    files = ('native_fusion.nim','native_platform.nim','handler_stream.nim','arm64_fusion.nim','x86_fusion.nim')
    sources = {name:(ROOT/'src/pvm/internal'/name).read_bytes() for name in files}
    try:
        instrument()
        source = ROOT/'tests/performance/pvm_sieve.nim'
        checks = NativeChecks(OUT)
        built, binary = checks.build(installed()[0],source,'cache-census',
            defines=(*native_defines(),'pvmArm64JitOwnerReceipt','pvmFusionCacheProbe'),
            cflags=('-I'+str(source.parent),'-I'+str(ROOT/'native/pvm_jit')),timeout=360)
        if built['exit_code']:
            raise RuntimeError(built['output'][-6000:])
        _, _, _, env = invocation('pinky')
        raw = checks.command([binary],'cache-census',environment=env)
        if raw['exit_code']:
            raise RuntimeError(raw['output'][-6000:])
        work = native_work(raw['output'])
        if not all(row['calls']==207604 and row['operations']==29085521 for row in work['work']):
            raise ValueError('The counter image changed native execution')
        counts = [tuple(map(int,row)) for row in re.findall(r'^PVM_CACHE,(\d+),(\d+),(\d+)$',raw['output'],re.M)]
        if len(counts)<5 or len(set(counts[-5:]))!=1:
            raise ValueError('The page cache census did not settle')
        queries,hits,fills = counts[-1]
        result = dict(queries=queries,hits=hits,fills=fills,hit_fraction=hits/queries,native=work)
        (OUT/'cache-census.json').write_text(json.dumps(result,indent=2)+'\n')
        print('Pinky page reuse',json.dumps(result),flush=True)
        return result
    finally:
        for name,content in sources.items():
            (ROOT/'src/pvm/internal'/name).write_bytes(content)


def main():
    """Qualify the current combined stack against landed master, including its receipt memo."""
    global OUT, ROLES
    OUT.mkdir(parents=True,exist_ok=True)
    root = OUT
    revision = checked_command(['git','rev-parse','HEAD']).decode().strip()
    if revision != os.environ.get('PVM_TARGET_REVISION'):
        raise ValueError('Checkout does not match the immutable production head')
    subprocess.run(['git','merge-base','--is-ancestor',MASTER,revision],cwd=ROOT,check=True)
    changed = checked_command(['git','diff','--name-only',MASTER,revision]).decode().splitlines()
    if set(changed) != set(ALL_FILES):
        raise ValueError('Unexpected complete combined feature diff')
    nim = [name for name in changed if name.endswith('.nim')]
    if set(nim) != set(FILES):
        raise ValueError('A baseline Nim source change is not covered by the overlay')
    patch = checked_command(['git','diff','--binary','--full-index','--no-ext-diff',MASTER,revision])
    (root/'feature.patch').write_bytes(patch)
    hashes = prepare()
    images,builds = build_variants()
    report = dict(status='running',arch=ARCH,host=host_identity(),master=MASTER,candidate=revision,
        patch_sha256=sha256(patch).hexdigest(),fixtures=hashes,builds=builds,repeats=[])
    report['host']['clang'] = checked_command(['clang','--version']).decode()
    report['source_seals'] = {name:sha256((ROOT/name).read_bytes()).hexdigest() for name in ALL_FILES}
    ordinary_roles = ROLES
    try:
        for index in (1,2):
            # Opposite starting roles accompany alternating order inside each complete eleven-pair batch.
            OUT = root/('repeat-'+str(index))
            OUT.mkdir(parents=True,exist_ok=True)
            ROLES = ordinary_roles if index == 1 else ordinary_roles[::-1]
            pairs = measure(images,('pinky','tick','sieve'),'jit')
            summary = summarize(pairs)
            report['repeats'].append(dict(folder=OUT.name,pairs=pairs,summary=summary))
            (root/'paired.json').write_text(json.dumps(report,indent=2)+'\n')
            print('Timing batch',index,json.dumps(summary),flush=True)
    finally:
        # Profiles and the private census always use the same fixed normal image paths.
        OUT,ROLES = root,ordinary_roles
    report['profiles'] = instruction_profiles(images)
    report['cache'] = cache_census()
    if checked_command(['git','diff','--name-only',revision,'--','src','tests','native','spec','tools','docs']).strip():
        raise ValueError('The production source changed during qualification')
    if any(sha256((ROOT/name).read_bytes()).hexdigest()!=value for name,value in report['source_seals'].items()):
        raise ValueError('A sealed production input changed')
    report['status'] = 'passed'
    (root/'paired.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    # Importing this private experiment never compiles or invokes a guest.
    main()
