"""Fix the 10-program sample and stage only the files the container needs. Reads student files as bytes only.
Env: TREE = checked-out IntroClass tree, WORK_DIR = output directory (data/raw/v56/recheck)."""
import hashlib, json, os, random, shutil
from pathlib import Path

PROBLEMS = ('smallest', 'median', 'grade')
SEED, K = 'v56/recheck', 10
tree, work = Path(os.environ['TREE']), Path(os.environ['WORK_DIR'])

kept, counts = [], {}
for prob in PROBLEMS:
    rels = sorted(str(p.relative_to(tree)) for p in tree.glob(f'{prob}/*/*/{prob}.c'))
    seen, n_det = set(), 0
    for rel in rels:
        meta_path = (tree / rel).parent / 'metadata.json'
        if not meta_path.exists() or json.loads(meta_path.read_text())['nondeterministic'] is not False:
            continue
        n_det += 1
        h = hashlib.sha256((tree / rel).read_bytes()).hexdigest()
        if h not in seen:
            seen.add(h)
            kept.append((prob, rel))
    counts[prob] = {'c_files': len(rels), 'deterministic': n_det, 'kept': len(seen)}
kept.sort()
sample = random.Random(SEED).sample(kept, K)

stage = work / 'sample'
if stage.exists():
    raise SystemExit('sample already staged; refusing to overwrite')
rows = []
for i, (prob, rel) in enumerate(sample):
    d = stage / f'p{i:02d}'
    d.mkdir(parents=True)
    shutil.copyfile(tree / rel, d / 'prog.c')
    rows.append({'id': f'p{i:02d}', 'problem': prob, 'path': rel,
                 'sha256': hashlib.sha256((tree / rel).read_bytes()).hexdigest()})
    (d / 'problem').write_text(prob + '\n')
for prob in sorted({p for p, _ in sample}):
    for suite in ('blackbox', 'whitebox'):
        dst = stage / 'tests' / prob / suite
        dst.mkdir(parents=True)
        for f in (tree / prob / 'tests' / suite).glob('*.in'):
            shutil.copyfile(f, dst / f.name)
(work / 'sample.json').write_text(json.dumps({'seed': SEED, 'k': K, 'counts': counts, 'sample': rows}, indent=1))
print(json.dumps(counts))
for r in rows:
    print(r['id'], r['problem'], r['path'][:28], r['sha256'][:12])
