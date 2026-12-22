#!/usr/bin/env python3
"""Resolve every offered desktop subset against a frozen real ALPM database.

Run inside a disposable Arch container with python + pyalpm. No package is
installed by this program. Physical union installation is a separate step.
"""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
import tomllib

DESKTOP_IDS = {"plasma": "kde"}


def offered(source):
    chooser = source / 'overlay/system/usr/local/bin/sunshine-desktops'
    catalogue = source / 'catalogue/apps.toml'
    targets = {n: set(p.split()) for n, p in re.findall(
        r'^add\s+(\w+)\s+"([^"\n]+)"', chooser.read_text(), re.M)}
    assert len(targets) == 16, f'Update matrix dimensions for changed chooser: {list(targets)}'
    for app in tomllib.loads(catalogue.read_text())['app']:
        if app.get('group') != 'Desktops':
            continue
        name = app['id'].removeprefix('desktop-')
        name = DESKTOP_IDS.get(name, name)
        assert name in targets, f'Catalogue desktop absent in chooser: {name}'
        assert not app.get('aur'), f'Add real AUR repository for {name}'
        targets[name].update(app.get('pacman', []) + app.get('sunshine', []))
    assert not any(p.startswith('sunshine-app-') for ps in targets.values() for p in ps)
    return {n: sorted(ps) for n, ps in targets.items()}, {
        str(p.relative_to(source)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (chooser, catalogue)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--config', type=Path, default=Path('/etc/pacman.conf'))
    parser.add_argument('--sync-dir', type=Path, default=Path('/var/lib/pacman/sync'))
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--extract-only', action='store_true')
    parser.add_argument('--limit', type=int, default=65535)
    parser.add_argument('--shard', default='0/1', help='K/N: resolve only masks with mask %% N == K')
    args = parser.parse_args()
    shard, shards = map(int, args.shard.split('/'))
    suffix = '' if shards == 1 else f'.{shard}'
    args.out.mkdir(parents=True, exist_ok=True)
    targets, source_hashes = offered(args.source)
    (args.out / 'desktop-targets.json').write_text(json.dumps(targets, indent=2) + '\n')
    if args.extract_only:
        print(' '.join(sorted(set(itertools.chain.from_iterable(targets.values())))))
        return
    import pyalpm
    repos = subprocess.check_output(['pacman-conf', '--config', str(args.config), '--repo-list'], text=True).split()
    sync_source = args.sync_dir
    dbpath = Path(f'/tmp/sunshine-matrix-db{suffix}')
    if dbpath.exists():
        shutil.rmtree(dbpath)
    sync_target = dbpath / 'sync'
    (dbpath / 'local').mkdir(parents=True)
    sync_target.mkdir()
    for repo in repos:
        database = sync_source / f'{repo}.db'
        if not database.is_file():
            raise SystemExit(f'Missing enabled repository database: {database}')
        shutil.copy2(database, sync_target / database.name)
    handle = pyalpm.Handle('/', str(dbpath))
    handle.arch = ['x86_64']
    dbs = [handle.register_syncdb(n, 0) for n in repos]
    groupmap = {}
    for db in dbs:
        for name, members in db.grpcache:
            groupmap.setdefault(name, []).extend(members)
    expanded = {}
    missing = []
    for name, specs in targets.items():
        pkgs = {}
        for spec in specs:
            pkg = next((p for db in dbs if (p := db.get_pkg(spec))), None)
            if pkg:
                pkgs[pkg.name] = pkg
            elif spec in groupmap:
                for pkg in groupmap[spec]:
                    pkgs.setdefault(pkg.name, pkg)
            else:
                missing.append((name, spec))
        expanded[name] = pkgs
    if missing:
        (args.out / 'desktop-missing.json').write_text(json.dumps(missing, indent=2)+'\n')
        raise SystemExit(f'Unresolved offered desktop targets: {missing}')
    (args.out / 'desktop-missing.json').unlink(missing_ok=True)
    names = list(targets)
    summary = {'source_sha256': source_hashes,
               'pacman_config_sha256': hashlib.sha256(args.config.read_bytes()).hexdigest(),
               'repositories': repos,
               'database_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in (dbpath / 'sync').glob('*.db')},
               'pyalpm': pyalpm.version(), 'libalpm': pyalpm.alpmversion(),
               'mode': 'real ALPM prepare from an empty local package database',
               'total': 0, 'failed': 0, 'failures': [], 'by_size': {}}
    start = time.monotonic()
    with gzip.open(args.out / f'desktop-matrix{suffix}.csv.gz', 'wt') as stream:
        writer = csv.writer(stream)
        writer.writerow(['mask', 'desktops', 'result', 'packages', 'closure_sha256'])
        for mask in range(1, min(args.limit, (1 << len(names))-1)+1):
            if mask % shards != shard:
                continue
            selected = [n for i, n in enumerate(names) if mask & (1 << i)]
            pkgs = {p.name: p for n in selected for p in expanded[n].values()}
            transaction = handle.init_transaction()
            try:
                for pkg in pkgs.values():
                    transaction.add_pkg(pkg)
                transaction.prepare()
                closure = sorted(f'{p.name} {p.version}' for p in transaction.to_add)
                digest = hashlib.sha256(('\n'.join(closure)+'\n').encode()).hexdigest()
                writer.writerow([mask, '+'.join(selected), 'PASS', len(closure), digest])
                summary['by_size'][str(len(selected))] = summary['by_size'].get(str(len(selected)), 0)+1
                if mask == (1 << len(names))-1:
                    (args.out / 'desktop-union-closure.txt').write_text('\n'.join(closure)+'\n')
            except pyalpm.error as error:
                summary['failed'] += 1
                summary['failures'].append({'mask': mask, 'desktops': selected, 'error': str(error)})
                writer.writerow([mask, '+'.join(selected), 'FAIL', 0, str(error)])
            finally:
                transaction.release()
            summary['total'] += 1
            if summary['total'] % 256 == 0:
                print(f'{mask}/{args.limit}: {summary["failed"]} failed; {time.monotonic()-start:.1f}s', flush=True)
                (args.out / f'desktop-matrix-progress{suffix}.json').write_text(json.dumps(summary, indent=2)+'\n')
    summary['seconds'] = round(time.monotonic()-start, 3)
    (args.out / f'desktop-matrix-summary{suffix}.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary, indent=2))
    raise SystemExit(bool(summary['failed']))


if __name__ == '__main__':
    main()
