#!/usr/bin/env python3
# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Recheck x86 control costs with an A/A control and exact-image cold/warm profiles."""

from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess

import compare
from native_checks import NativeChecks
from pvm_ci_performance import parse_application
from pvm_instruction_profile import calibrate_scope, collect, exclusive_costs, profile_counts
from pvm_native_ci import host_identity
from pvm_native_samples import validate_native_sample_totals
from pvm_x86_jit_profile import selected_symbol


ROOT = Path.cwd()
OUT = ROOT/'build/pvm-page-costs'


def profiles(images):
    """Retain the first and final complete invocation from the normal timing executables."""
    checks = NativeChecks(OUT)
    report = dict(builds=[], controls=[])
    calibrate_scope(checks, report)
    ordinary = checks.command

    def command(args, name, **kwargs):
        """Allow the ordinary asynchronous compiler worker to progress under Valgrind."""
        if args[:2] == ['valgrind', '--tool=callgrind']:
            # Fair scheduling preserves native admission instead of timing a delayed interpreter.
            args = [args[0], '--fair-sched=yes', '--scheduling-quantum=1000', *args[1:]]
        return ordinary(args, name, **kwargs)

    checks.command = command
    result = dict(calibration=report)
    for case, prefix in (('sieve', 'runPreparedKernel'), ('tick', 'runPreparedDoom')):
        # These are the two control costs under investigation; Pinky already has exact-head profiles.
        result[case] = {}
        driver, size, extra, env = compare.invocation(case)
        for role in compare.ROLES:
            # Hash these exact unmodified timing images before and after the instruction collector.
            binary = images[role, driver]
            image_hash = sha256(binary.read_bytes()).hexdigest()
            symbols = ordinary(['nm', '--defined-only', binary], case+'-'+role+'-symbols')
            if symbols['exit_code']:
                raise RuntimeError('Cannot identify the selected invocation scope')
            scope = selected_symbol(symbols['output'], prefix)
            name = 'profile-'+case+'-'+role
            run, last = collect(checks, binary, name, scope, env, 720,
                                dump_symbols=(scope,), executions=13)
            if run['exit_code'] or sha256(binary.read_bytes()).hexdigest() != image_hash:
                raise RuntimeError('Profile failed or the normal image changed')
            parsed = parse_application(run['output'], 'jit', case, size, *extra, require_full=True)
            if parsed['policy']['actual'] != 'jit' or len(parsed['invocation']['samples']) != 13:
                raise ValueError('Profile lost the original checked JIT invocation')
            if case == 'sieve':
                # The bitmap loop must remain one complete native call in every settled frame.
                samples = validate_native_sample_totals(parsed['diagnostics']['scope_observations'],
                    parsed['native'], 'jit', 'guest-process')['samples']
                for index in range(5, 13):
                    delta = {key: samples[index][key]-samples[index-1][key]
                             for key in ('calls', 'operations', 'branches', 'headers')}
                    if delta != dict(calls=1, operations=104999982, branches=1, headers=1):
                        raise ValueError('Sieve profile changed native work')
            cold = last.with_name(last.name.rsplit('.', 1)[0]+'.1')
            result[case][role] = dict(binary_sha256=image_hash, scope=scope,
                cold=dict(events=profile_counts(cold.read_text()),
                          own=exclusive_costs(cold.read_text())),
                warm=dict(events=profile_counts(last.read_text()),
                          own=exclusive_costs(last.read_text())),
                native=parsed['native'])
        for phase in ('cold', 'warm'):
            # Instruction and branch counts describe added work; instrumented clocks are discarded.
            left = result[case]['master'][phase]['events']['Ir']
            right = result[case]['candidate'][phase]['events']['Ir']
            print(case, phase, 'Ir', left, right, 100*(right/left-1), flush=True)
    return result


def main():
    """Keep the feature, landed baseline and environment fixed while repeating the suspicious costs."""
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        raise ValueError('This focused diagnostic requires native Linux x86-64')
    revision = compare.checked_command(['git', 'rev-parse', 'HEAD']).decode().strip()
    if revision != os.environ.get('PVM_TARGET_REVISION'):
        raise ValueError('Wrong immutable candidate head')
    subprocess.run(['git', 'merge-base', '--is-ancestor', compare.MASTER, revision], check=True)
    changed = compare.checked_command(['git', 'diff', '--name-only', compare.MASTER,
                                       revision]).decode().splitlines()
    if set(changed) != set(compare.FILES):
        raise ValueError('Unexpected complete feature patch')
    OUT.mkdir(parents=True, exist_ok=True)
    compare.OUT = OUT
    compare.FIXTURES = OUT/'fixtures'
    fixtures = compare.prepare()
    images, builds = compare.build_variants()
    report = dict(master=compare.MASTER, candidate=revision, host=host_identity(),
                  fixtures=fixtures, builds=builds, repeats=[])
    report['host']['clang'] = compare.checked_command(['clang', '--version']).decode()
    destination = OUT/'results.json'
    original_roles = compare.ROLES
    try:
        for index in range(3):
            # First bound ordinary process/order noise with the same baseline executable in both roles.
            compare.OUT = OUT/('aa-control' if index == 0 else 'repeat-'+str(index))
            compare.OUT.mkdir(parents=True, exist_ok=True)
            selected = ({(role, driver): images['master', driver]
                         for role in original_roles for driver in ('sieve', 'doom')}
                        if index == 0 else images)
            # Reverse the complete second A/B batch as well as alternating roles within each batch.
            compare.ROLES = original_roles[::-1] if index == 2 else original_roles
            pairs = compare.measure(selected, ('pinky', 'tick', 'sieve'), 'jit')
            summary = compare.summarize(pairs)
            report['repeats'].append(dict(folder=str(compare.OUT.relative_to(OUT)),
                                          summary=summary, pairs=pairs))
            destination.write_text(json.dumps(report, indent=2)+'\n')
            print('Timing batch', index, json.dumps(summary), flush=True)
    finally:
        # Profile paths and role identities must not depend on the final measurement batch.
        compare.OUT = OUT
        compare.ROLES = original_roles
    report['profiles'] = profiles(images)
    if compare.checked_command(['git', 'diff', '--name-only', revision, '--',
                                'src', 'tests', 'native', 'tools']).strip():
        raise ValueError('The candidate source changed during diagnosis')
    destination.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    # Importing this private experiment never compiles or executes a guest.
    main()
