# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Write a signed source list for each whole-mirror APT attempt on Ubuntu 26.04 CI."""

from pathlib import Path
import platform
import sys


KEYRING = Path('/usr/share/keyrings/ubuntu-archive-keyring.gpg')
MIT_MIRROR = 'https://mirrors.mit.edu/ubuntu/'
KERNEL_MIRROR = 'https://mirrors.edge.kernel.org/ubuntu/'
ARCHIVE = 'https://archive.ubuntu.com/ubuntu/'
SECURITY = 'https://security.ubuntu.com/ubuntu/'
PORTS = 'https://ports.ubuntu.com/ubuntu-ports/'


def write_sources(directory, release=None, machine=None, keyring=KEYRING):
    """Return candidate lists in attempt order, with the same suites and Ubuntu signing key."""
    release = platform.freedesktop_os_release() if release is None else release
    machine = platform.machine() if machine is None else machine
    if release.get('ID') != 'ubuntu' or release.get('VERSION_CODENAME') != 'resolute':
        return ()  # Other releases keep the runner's sources.
    if machine in ('aarch64', 'arm64'):
        official = (PORTS, PORTS)  # Ubuntu publishes ARM packages from its ports archive.
    elif machine in ('x86_64', 'amd64'):
        official = (ARCHIVE, SECURITY)  # Native amd64 retains its official security endpoint.
    else:
        return ()  # Only the two supported CI populations have explicit source candidates.
    if not keyring.is_file():
        raise ValueError('The Ubuntu archive signing keyring is missing')

    directory = directory.resolve()
    directory.chmod(0o755)  # APT's sandbox user needs to traverse the temporary directory.
    sources = []
    for name, (archive, security) in (('mit', (MIT_MIRROR, MIT_MIRROR)),
                                      ('kernel', (KERNEL_MIRROR, KERNEL_MIRROR)),
                                      ('official', official)):
        # Keep all indexes and packages on one configuration for each bounded attempt.
        target = directory / f'ubuntu-ci-{name}.list'
        suites = [(archive, 'resolute'), (archive, 'resolute-updates'),
                  (archive, 'resolute-backports'), (security, 'resolute-security')]
        target.write_text(''.join(f'deb [signed-by={keyring}] {uri} {suite} '
                                  'main restricted universe multiverse\n'
                                  for uri, suite in suites))
        target.chmod(0o644)
        sources.append(target)
    return tuple(sources)


if __name__ == '__main__':
    # Standard output carries only the ordered source paths for Make.
    for source in write_sources(Path(sys.argv[1])):
        print(source)
