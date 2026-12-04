#!/usr/bin/env python3
# Copyright (c) 2026 Ragnarök contributors
# SPDX-License-Identifier: MIT OR Apache-2.0

"""Initialize recorded upstream gitlinks, using focused checkouts for large JAM vector and conformance repositories.

Exposes initialize_vectors, prefetch_blobs and a setup CLI that checks out recorded submodule pins,
including focused vector/conformance checkouts and batched provisioning of consumed pinned blobs.
"""
import argparse
import json
import os
import re
from pathlib import Path
import subprocess
from download_retry import run as acquire

ROOT=Path(__file__).resolve().parents[1]


# Execute structured Git arguments without shell interpolation or upstream scripts.
def git(*args,cwd=None,output=False):
    if cwd is None:
        cwd=ROOT # Resolve the owning checkout when called, including isolated local fixtures.
    command=['git','-C',str(cwd),*args]
    if output:
        return subprocess.check_output(command,text=True).strip()
    if args[0] in ('clone', 'fetch', 'checkout', 'sparse-checkout') or args[:2] == ('submodule', 'update'):
        # Sparse checkout can lazily fetch missing blobs; status and integrity queries remain local.
        acquire(command)
    else:
        subprocess.run(command,check=True)


# Keep the large trace/STF corpus out of the working tree while retaining its exact upstream Git revision.
def initialize_vectors(path,revision,url):
    if not (path/'.git').exists():
        # Partial/no-checkout clone fetches metadata first; only selected blobs are materialized below.
        git('clone','--depth=1','--filter=blob:none','--no-checkout',url,str(path))
        git('fetch','--depth=1','origin',revision,cwd=path)
        metadata=Path(git('rev-parse','--absolute-git-dir',cwd=path,output=True))
        (metadata/'info/sparse-checkout').write_text('/*\n!/*/\n/codec/\n/stf/\n!/stf/*/\n/stf/safrole/\n')
        git('config','core.sparseCheckout','true',cwd=path)
        git('checkout','--detach',revision,cwd=path)
        git('submodule','absorbgitdirs','--',str(path.relative_to(ROOT)))
    else:
        # Existing clean checkouts can be narrowed without changing their pinned commit or local data.
        git('sparse-checkout','set','--cone','codec','stf/safrole',cwd=path)


# Keep multi-gigabyte historical reports and the independent nested vector repository out of ordinary setup.
def initialize_conformance(path, revision, url):
    """Materialize the pinned protocol and CLI tools only, without running upstream code or following its branch."""
    if not (path/'.git').exists():
        relative = str(path.relative_to(ROOT))
        listing = git('config', '--file', str(ROOT/'.gitmodules'), '--get-regexp',
                      r'^submodule\..*\.path$', output=True)
        names = [key[len('submodule.'):-len('.path')] for key, value in
                 (line.split(maxsplit=1) for line in listing.splitlines()) if value == relative]
        assert len(names) == 1, 'Conformance submodule name must resolve uniquely'
        retained = Path(git('rev-parse', '--git-path', 'modules/'+names[0], output=True))
        if not retained.is_absolute():
            retained = ROOT/retained # Public Git path resolution supports ordinary clones and linked worktrees.
        if retained.is_dir():
            assert not path.exists() or not any(path.iterdir()), 'Nonempty uninitialized conformance checkout'
            # Git retained this submodule after deinit; configure its sparse scope before native reconnection.
            git('--git-dir='+str(retained), '--work-tree='+str(path),
                'sparse-checkout', 'set', '--cone', 'fuzz-proto', 'scripts')
        else:
            # A fresh CI clone fetches only tree metadata until its selected source paths are known.
            git('clone', '--depth=1', '--filter=blob:none', '--no-checkout', url, str(path))
            git('fetch', '--depth=1', 'origin', revision, cwd=path)
            git('sparse-checkout', 'set', '--cone', 'fuzz-proto', 'scripts', cwd=path)
            git('checkout', '--detach', revision, cwd=path)
            git('submodule', 'absorbgitdirs', '--', relative)
    else:
        # Source preflight already refused local edits; narrowing retains all selected pinned files.
        git('sparse-checkout', 'set', '--cone', 'fuzz-proto', 'scripts', cwd=path)


# Fetch only consumed pinned blobs together; individual lazy Git reads otherwise incur one network round trip each.
def prefetch_blobs(path, revision, names):
    names = set(names)
    if not names:
        return
    listing = subprocess.check_output(
        ['git', '-C', str(path), 'ls-tree', '-rz', revision, '--', *sorted(names)])
    objects = {}
    # Resolve paths against the immutable tree, and reject absent paths or directories before fetching anything.
    for record in listing.split(b'\0'):
        if record:
            metadata, name = record.split(b'\t', 1)
            _, kind, oid = metadata.decode().split()
            if kind != 'blob':
                raise ValueError(f'Expected pinned blob: {name!r}')
            objects[name.decode()] = oid
    if objects.keys() != names:
        raise ValueError(f'Missing pinned blobs: {sorted(names - objects.keys())}')
    # Enumerate local IDs because Git 2.43 can abort a named lookup for an absent promisor object.
    local_ids = git('cat-file', '--batch-all-objects', '--unordered',
                    '--batch-check=%(objectname)', cwd=path, output=True)
    missing = sorted(set(objects.values()).difference(local_ids.splitlines()))
    if missing:
        # Explicit blob wants retain the pinned commit, sparse checkout and all existing refs unchanged.
        acquire(['git', '-C', str(path), '-c', 'fetch.negotiationAlgorithm=noop',
                        'fetch', 'origin', '--no-tags', '--no-write-fetch-head',
                        '--recurse-submodules=no', '--filter=blob:none', '--stdin'],
                       input='\n'.join(missing)+'\n', text=True, check=True)


def initialize_vector_preview(path):
    """Retain the separately qualified vector source without changing the supervisor-era checkout."""
    preview = json.loads((ROOT/'spec/pins.json').read_text()).get('vectors_preview')
    if preview is None:
        return  # Older source pins have no explicitly selected preview.
    revision = preview['commit']
    if re.fullmatch(r'[0-9a-f]{40}', revision) is None or ROOT/preview['path'] != path:
        raise ValueError('Invalid vector preview identity')
    ref = 'refs/ragnarok/vectors/preview/' + revision
    local = subprocess.run(['git', '-C', str(path), 'cat-file', '-e', revision+'^{commit}'],
                           env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}, capture_output=True)
    if local.returncode:
        git('fetch', '--depth=1', '--filter=blob:none', '--no-tags',
            '--no-recurse-submodules', '--no-write-fetch-head', 'origin', revision+':'+ref,
            cwd=path)
    else:
        git('update-ref', ref, revision, cwd=path)  # Retain the exact selected history against collection.
    prefetch_blobs(path, revision, preview['git_blobs'])


def prefetch_polkavm_history(path, revision, names):
    """Keep the pinned historical commit and selected blobs beside the active checkout."""
    if not isinstance(revision, str) or re.fullmatch(r'[0-9a-f]{40}', revision) is None:
        raise ValueError('Invalid PolkaVM guest generation revision')
    ref = 'refs/ragnarok/polkavm/guest-artifact/'+revision
    # Detect missing history without lazy fetch; only this setup path may provision it.
    check = subprocess.run(['git', '-C', str(path), 'cat-file', '-e', revision+'^{commit}'],
                           env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}, capture_output=True)
    if check.returncode:
        git('fetch', '--depth=1', '--filter=blob:none', '--no-tags', '--no-recurse-submodules',
            '--no-write-fetch-head', 'origin', revision+':'+ref, cwd=path)
    else:
        # A locally available object can be retained without contacting the remote.
        git('update-ref', ref, revision, cwd=path)
    prefetch_blobs(path, revision, names)


def initialize_polkavm_history(path, active):
    """Provision only historical blob names owned by validated frozen guest descriptors."""
    from native_dependencies import require_submodule
    from pvm_guest_provenance import GUESTS, HISTORICAL_LOCKS, frozen_guest

    pins = json.loads((ROOT/'spec/polkavm-pins.json').read_text())
    assert pins['commit'] == active and require_submodule(pins) == path
    revision = pins['guest_artifact_commit']
    names = set(HISTORICAL_LOCKS)
    for guest in GUESTS:
        _, provenance = frozen_guest(ROOT/'tests/fixtures', guest, revision)
        names.update(provenance['upstream_sources'])
        if prefix := provenance.get('upstream_prefix'):
            names.add(prefix['path'])
    prefetch_polkavm_history(path, revision, names)
    assert git('rev-parse', 'HEAD', cwd=path, output=True) == active


# Distinguish real source edits from a clean nested checkout left at its previous recorded pin.
def require_pristine(path, label):
    staged=git('diff','--cached','--name-only','--ignore-submodules=none',cwd=path,output=True)
    changes=git('status','--porcelain','--untracked-files=normal',
                '--ignore-submodules=all',cwd=path,output=True)
    assert not staged and not changes, f'Modified source checkout: {label}'
    if (path/'.gitmodules').exists():
        # Inspect indexed nested gitlinks independently, so ignore preferences cannot conceal real child edits.
        for record in git('ls-files','--stage','-z',cwd=path,output=True).split('\0'):
            if not record:
                continue # Git's final NUL is not another entry.
            header,name=record.split('\t',1)
            if header.split()[0]=='160000' and (path/name/'.git').exists():
                require_pristine(path/name, label+'/'+name)


# Preflight the complete selected batch before moving any clean source checkout.
def source_records(selected):
    records=[]
    listing=git('config','--file',str(ROOT/'.gitmodules'),'--get-regexp',r'^submodule\..*\.path$',output=True)
    known=set()
    for line in listing.splitlines():
        key,relative=line.split(maxsplit=1)
        known.add(relative)
        if selected and relative not in selected:
            continue # Focused Make consumers must not provision unrelated source families.
        assert relative.startswith('vendor/') and '..' not in Path(relative).parts
        record=git('ls-files','--stage','--',relative,output=True).split(maxsplit=3)
        assert len(record)==4 and record[0]=='160000' and record[2]=='0', f'Missing/resolved gitlink required: {relative}'
        revision=record[1]
        url=git('config','--file',str(ROOT/'.gitmodules'),'--get',key.removesuffix('.path')+'.url',output=True)
        assert url.startswith('https://github.com/')
        path=ROOT/relative
        metadata = Path(git('rev-parse', '--git-path',
                            'modules/'+key[len('submodule.'):-len('.path')], output=True))
        if not metadata.is_absolute():
            # Linked parent worktrees can report an absolute shared metadata directory instead.
            metadata = ROOT/metadata
        first_checkout = not (path/'.git').exists() and not metadata.exists()
        if (path/'.git').exists():
            # A clean old revision is expected after a parent update; real edits, including nested edits, remain a refusal.
            require_pristine(path, relative)
        else:
            # Only an absent or empty source directory belongs to this first initialization.
            assert not path.is_symlink(), f'Symlink source checkout: {relative}'
            assert not path.exists() or (path.is_dir() and not any(path.iterdir())), \
                f'Nonempty uninitialized source checkout: {relative}'
            if metadata.exists():
                # Deinitialization can retain staged user bytes; an empty path does not make that repository new.
                staged = git('--git-dir', str(metadata), 'diff', '--cached', '--name-only', output=True)
                assert not staged, f'Modified source checkout: {relative}'
        records.append((relative,revision,url,first_checkout))
    assert selected <= known, f'Unknown source paths: {sorted(selected-known)}'
    return records


# Align static read-only sources to indexed pins without following remote branches or changing local edits.
def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefetch-blobs', action='store_true',
                        help='Provision consumed pinned vector blobs before Python verification')
    parser.add_argument('paths', nargs='*', help='Optional submodule paths to check out at recorded pins')
    arguments = parser.parse_args(arguments)
    records=source_records(set(arguments.paths))
    for relative,revision,url,first_checkout in records:
        path=ROOT/relative
        if relative=='vendor/jamtestvectors':
            initialize_vectors(path,revision,url) # Preserve focused sparse/partial checkout during initial and later pin updates.
        elif relative=='vendor/jam-conformance':
            initialize_conformance(path, revision, url)
        # Conformance's nested vectors are historical upstream data, not a replacement for our separately pinned vectors.
        recursive = () if relative=='vendor/jam-conformance' else ('--recursive',)
        # A failed first checkout can leave HEAD at the pin with an empty index; an ordinary retry then skips it.
        # Only a just-preflighted empty path with no retained Git metadata is owned here; existing sources never use force.
        complete_first_checkout = ('--force',) if first_checkout else ()
        # Explicit checkout overrides configured merge/rebase/custom update strategies, including nested sources.
        git('submodule','update','--init',*recursive,'--checkout',*complete_first_checkout,'--depth=1',
            '--filter=blob:none','--',relative)
        assert git('rev-parse','HEAD',cwd=path,output=True)==revision, f'Wrong checkout: {relative}'
        require_pristine(path, relative) # A correct HEAD alone cannot certify a completed source checkout.
        if relative=='vendor/jamtestvectors':
            initialize_vector_preview(path)
        if relative=='vendor/polkavm':
            initialize_polkavm_history(path, revision)
        elif relative=='vendor/jamtestvectors' and arguments.prefetch_blobs:
            # Only Python provenance consumes the complete pinned blob set; native jobs keep focused setup.
            vectors = json.loads((ROOT/'spec/pins.json').read_text())['vectors']
            assert vectors['path'] == relative and vectors['commit'] == revision, 'Vector pin/gitlink mismatch'
            prefetch_blobs(path, revision, vectors.get('git_blobs', {}))
    print('Pinned source submodules ready.')


# Importing this module never starts downloads or modifies any Git checkout.
if __name__=='__main__':
    main()
