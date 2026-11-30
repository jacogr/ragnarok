#!/usr/bin/env python3
# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Inspect normal executable layout and test one cold-emitter inlining boundary."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

import compare
from native_checks import NativeChecks
from pvm_ci_performance import execution_environment
from pvm_jit_platform import native_defines
from pvm_native_ci import host_identity
from setup_nimony import cache_directory, installed


ROOT = Path.cwd()
OUT = ROOT/'build/pvm-page-costs'


def build_variants(roles=('master', 'candidate', 'rebuild', 'noinline')):
    """Use identical source, generated-C, cache and output paths with a fresh private cache each time."""
    sources = {name: (ROOT/name).read_bytes() for name in compare.FILES}
    baseline = {name: compare.checked_command(['git', 'show', compare.MASTER+':'+name])
                for name in compare.FILES}
    name = 'src/pvm/internal/x86_fusion.nim'
    original = sources[name].decode()
    before = 'nextLabel: var byte, access: X86FusionAccess): bool ='
    after = 'nextLabel: var byte, access: X86FusionAccess): bool {.noinline.} ='
    if original.count(before) != 1:
        raise ValueError('The selected cold emitter signature is ambiguous')
    modified = original.replace(before, after)
    images, evidence = {}, {}
    compiler, _ = installed()
    compile_folder = ROOT/'build/tests/pvm-performance'
    compile_folder.mkdir(parents=True, exist_ok=True)
    try:
        for role in roles:
            # Rebuilt master is a source-equal build control, beyond the earlier same-image A/A control.
            selected = baseline if role in ('master', 'rebuild', 'separate-master') else sources
            for name, content in selected.items():
                (ROOT/name).write_bytes(content)
            if role == 'noinline':
                # This private overlay tests only the cold emission boundary, with no runtime counters.
                (ROOT/'src/pvm/internal/x86_fusion.nim').write_text(modified)
            checks = NativeChecks(compile_folder)
            for driver in ('sieve', 'doom'):
                source = ROOT/'tests/performance'/('pvm_'+driver+'.nim')
                # Match the maintained production performance driver's generated-C and output paths.
                label = 'current-'+('guest' if driver == 'sieve' else 'doom')
                cache = cache_directory(compiler, compile_folder, label)
                if not cache.resolve().is_relative_to(compile_folder.resolve()):
                    raise ValueError('Private compiler cache escapes this diagnostic')
                if cache.exists():
                    # Delete only this owned generated cache; compiler/dependency sources remain pristine.
                    shutil.rmtree(cache)
                row, binary = checks.build(compiler, source, label,
                    defines=(*native_defines(), 'pvmArm64JitOwnerReceipt'),
                    cflags=('-I'+str(source.parent), '-I'+str(ROOT/'native/pvm_jit')),
                    link_flags=('-Wl,-z,separate-code',) if role.startswith('separate-') else (),
                    environment=execution_environment(), timeout=360)
                if row['exit_code']:
                    raise RuntimeError(row['output'][-5000:])
                # Archive after compilation; role names never reach the generated C or linker recipe.
                archived = OUT/(role+'-'+driver)
                shutil.copy2(binary, archived)
                log = OUT/(role+'-'+driver+'-build.log')
                shutil.copyfile(ROOT/row['log'], log)
                images[role, driver] = archived
                evidence[role+'-'+driver] = dict(command=row['command'],
                    sha256=sha256(archived.read_bytes()).hexdigest(), log=str(log.relative_to(ROOT)))
    finally:
        # Later timing and source seals always observe the unchanged candidate tree.
        for name, content in sources.items():
            (ROOT/name).write_bytes(content)
    overlay = dict(source='src/pvm/internal/x86_fusion.nim',
                   original_sha256=sha256(original.encode()).hexdigest(),
                   overlay_sha256=sha256(modified.encode()).hexdigest(), before=before, after=after)
    return images, evidence, overlay


def retain_machine_code(images):
    """Keep exact ELF images, symbol extents and disassembly for reproducible hot-path comparison."""
    checks = NativeChecks(OUT)
    for (role, driver), binary in images.items():
        # Full evidence remains in artifacts; the controller prints no disassembly to the job log.
        for tool, args in (('symbols', ['nm', '-S', '--defined-only', '--size-sort']),
                           ('disassembly', ['objdump', '-d', '--no-show-raw-insn']),
                           ('sections', ['objdump', '--section-headers']),
                           ('segments', ['readelf', '--program-headers'])):
            result = checks.command([*args, binary], role+'-'+driver+'-'+tool)
            if result['exit_code']:
                raise RuntimeError('Cannot retain '+tool+' for '+str(binary))


def main():
    """Separate the known feature cost from one proposed host-compilation boundary on one runner."""
    revision = compare.checked_command(['git', 'rev-parse', 'HEAD']).decode().strip()
    if revision != os.environ.get('PVM_TARGET_REVISION'):
        raise ValueError('Wrong immutable candidate head')
    host = host_identity()
    if host['system'] != 'Linux' or host['architecture'] != 'x86_64':
        raise ValueError('Layout diagnosis requires native x86-64 Linux')
    subprocess.run(['git', 'merge-base', '--is-ancestor', compare.MASTER, revision], check=True)
    changed = compare.checked_command(['git', 'diff', '--name-only', compare.MASTER,
                                       revision]).decode().splitlines()
    if set(changed) != set(compare.FILES):
        raise ValueError('Unexpected complete feature patch')
    OUT.mkdir(parents=True, exist_ok=True)
    compare.OUT = OUT
    compare.FIXTURES = OUT/'fixtures'
    fixtures = compare.prepare()
    images, builds, overlay = build_variants()
    retain_machine_code(images)
    report = dict(master=compare.MASTER, candidate=revision, host=host, fixtures=fixtures,
                  builds=builds, overlay=overlay, comparisons=[])
    destination = OUT/'layout.json'
    report['source_equal_build_hashes_match'] = all(builds['master-'+driver]['sha256'] ==
        builds['rebuild-'+driver]['sha256'] for driver in ('sieve', 'doom'))
    for label in ('rebuild', 'current', 'noinline'):
        # Reproduce the current cost on this runner before assessing the single source hypothesis.
        compare.OUT = OUT/label
        compare.OUT.mkdir(parents=True, exist_ok=True)
        selected = {
            (role, driver): images['master' if role == 'master' else
                                  'candidate' if label == 'current' else label, driver]
            for role in compare.ROLES for driver in ('sieve', 'doom')}
        pairs = compare.measure(selected, ('pinky', 'tick', 'sieve'), 'jit')
        summary = compare.summarize(pairs)
        report['comparisons'].append(dict(variant=label, summary=summary, pairs=pairs))
        destination.write_text(json.dumps(report, indent=2)+'\n')
        print(label, json.dumps(summary), flush=True)
    if compare.checked_command(['git', 'diff', '--name-only', revision, '--',
                                'src', 'tests', 'native', 'tools']).strip():
        raise ValueError('A source overlay escaped the private build')


if __name__ == '__main__':
    # Importing the probe never changes sources, builds executables or launches workloads.
    main()
