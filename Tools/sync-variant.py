#!/usr/bin/env python3
"""
Keep a cover-art variant of an issue in sync with its base issue.

A variant (e.g. a holiday cover) is the same issue with different cover art.
Author content in the base issue, then run this to copy everything into the
variant EXCEPT the cover images ({lang}/page0/images/), which the variant owns.
Files that exist only in the variant (outside page0/images) are removed so the
two never drift. Manifests are regenerated afterwards.

Usage (from the PivotMagazine-WOSA repo root):
    python3 Tools/sync-variant.py --base Issues/2026-Winter --variant Issues/2026-Winter-Holiday
"""
import argparse
import pathlib
import shutil
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).parent.parent.resolve()
KEEP_FILES = {'issue.json'}
SKIP_DIRS = {'staging'}     # authoring scratch (markdown, source art): never copied to the variant


def is_cover_art(rel: pathlib.Path) -> bool:
    parts = rel.parts
    return len(parts) >= 3 and parts[1] == 'page0' and parts[2] == 'images'


def files(root: pathlib.Path):
    return {p.relative_to(root) for p in root.rglob('*')
            if p.is_file() and p.relative_to(root).parts[0] not in SKIP_DIRS}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base', required=True)
    p.add_argument('--variant', required=True)
    p.add_argument('--lang', action='append', help='languages to regenerate manifests for (default: en)')
    args = p.parse_args()
    base, var = REPO_ROOT / args.base, REPO_ROOT / args.variant
    for d in (base, var):
        if not d.is_dir():
            sys.exit(f'Error: {d} not found')

    b, v = files(base), files(var)
    copied = removed = 0
    for rel in sorted(b):
        if rel.name in KEEP_FILES and len(rel.parts) == 1 or is_cover_art(rel) or rel.name == 'manifest.json':
            continue
        src, dst = base / rel, var / rel
        if not dst.exists() or src.read_bytes() != dst.read_bytes():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    for rel in sorted(v - b):
        if (len(rel.parts) == 1 and rel.name in KEEP_FILES) or is_cover_art(rel):
            continue
        (var / rel).unlink()
        removed += 1
    for d in sorted((p for p in var.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(d.iterdir()):
            d.rmdir()                      # prune folders emptied by the sync
    print(f'Synced {args.base} -> {args.variant}: {copied} copied, {removed} removed (cover art untouched).')

    for lang in args.lang or ['en']:
        subprocess.check_call([sys.executable, str(REPO_ROOT / 'Tools' / 'gen-manifest.py'),
                               '--issue', args.variant, '--lang', lang])


if __name__ == '__main__':
    main()
