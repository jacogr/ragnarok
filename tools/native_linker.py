# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Share the native ELF linker policy between shipped and checked application images.

On Linux x86-64, growth in read-only constants or unwind records can shift the start of
executable code by sixteen bytes, changing interpreter instruction alignment without changing
its instructions. LLD's separate-code policy starts executable segments on a page boundary.
Keep this default in the shipped peer and verification recipes alike. ARM's larger segment
padding had no measured benefit, so ARM retains the existing LLD layout; Darwin uses its native
linker. This policy changes placement, never checked code generation or PVM execution rules.

Archived x86 receipts retain both known segment policies. Their consumers still compare the
entire ordered build command, so acknowledging the earlier policy does not admit extra flags.
"""

import platform


LLD = '--passL:-fuse-ld=lld'
SEPARATE_CODE = '--passL:-Wl,-z,separate-code'


def native_linker_flags(system=None, machine=None):
    """Return fresh linker arguments for the selected native host, with no environment opt-in."""
    system = platform.system() if system is None else system
    if system != 'Linux':
        # Other supported hosts retain their compiler's native linker.
        return []
    machine = (platform.machine() if machine is None else machine).lower()
    if machine in ('x86_64', 'amd64', 'x64'):
        # Stabilize instruction alignment independently of preceding read-only/unwind growth.
        return [LLD, SEPARATE_CODE]
    # ARM retains its existing LLD policy without the larger maximum-page-size padding.
    return [LLD]


def recorded_x86_linker_flags(command):
    """Select one known archived ELF policy; callers must still require the complete exact recipe.

    Membership selects an expected list, not a subset acceptance rule. A duplicate, reordered
    or foreign argument remains unequal to the caller's full ordered expected command.
    """
    if SEPARATE_CODE in command:
        # Current receipts retain the explicit page-separated executable layout.
        return [LLD, SEPARATE_CODE]
    # Older sealed receipts used LLD's default layout and remain independently readable.
    return [LLD]
