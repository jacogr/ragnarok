#!/usr/bin/env python3
# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Test a stable Linux executable-segment boundary against the measured placement sensitivity."""

import json
import os
import subprocess

import compare
import layout
from pvm_native_ci import host_identity


def main():
    """Change only the ELF segment policy, keeping ordinary source, code generation and inputs fixed."""
    revision = compare.checked_command(['git', 'rev-parse', 'HEAD']).decode().strip()
    if revision != os.environ.get('PVM_TARGET_REVISION'):
        raise ValueError('Wrong immutable candidate head')
    host = host_identity()
    if host['system'] != 'Linux' or host['architecture'] not in ('x86_64', 'arm64'):
        raise ValueError('Segment comparison requires a supported native Linux runner')
    subprocess.run(['git', 'merge-base', '--is-ancestor', compare.MASTER, revision], check=True)
    changed = compare.checked_command(['git', 'diff', '--name-only', compare.MASTER,
                                       revision]).decode().splitlines()
    if set(changed) != set(compare.FILES):
        raise ValueError('Unexpected complete feature patch')
    out = layout.OUT
    out.mkdir(parents=True, exist_ok=True)
    compare.OUT = out
    compare.FIXTURES = out/'fixtures'
    fixtures = compare.prepare()
    roles = ('master', 'candidate', 'separate-master', 'separate-candidate')
    images, builds, _ = layout.build_variants(roles)
    layout.retain_machine_code(images)
    report = dict(master=compare.MASTER, candidate=revision, host=host, fixtures=fixtures,
                  builds=builds, comparisons=[], flag='-Wl,-z,separate-code')
    destination = out/'sections.json'
    pairs = (('default', 'master', 'candidate'),
             ('baseline-layout', 'master', 'separate-master'),
             ('feature-layout', 'separate-master', 'separate-candidate'),
             ('combined-layout', 'master', 'separate-candidate'))
    for label, baseline, feature in pairs:
        # Separate the linker-only effect, the cache effect under fixed alignment and their combined result.
        compare.OUT = out/label
        compare.OUT.mkdir(parents=True, exist_ok=True)
        selected = {(role, driver): images[baseline if role == 'master' else feature, driver]
                    for role in compare.ROLES for driver in ('sieve', 'doom')}
        measured = compare.measure(selected, ('pinky', 'tick', 'sieve'), 'jit')
        summary = compare.summarize(measured)
        report['comparisons'].append(dict(variant=label, baseline=baseline, feature=feature,
                                          summary=summary, pairs=measured))
        destination.write_text(json.dumps(report, indent=2)+'\n')
        print(label, json.dumps(summary), flush=True)
    if compare.checked_command(['git', 'diff', '--name-only', revision, '--',
                                'src', 'tests', 'native', 'tools']).strip():
        raise ValueError('The production source changed during the linker comparison')


if __name__ == '__main__':
    # Importing this private experiment never invokes a compiler, linker or guest.
    main()
