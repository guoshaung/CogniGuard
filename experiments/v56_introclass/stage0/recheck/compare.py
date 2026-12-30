"""Compare with metadata.json. Env: TREE, WORK_DIR.
  compare.py recorded : NO execution; apply the checker to the outputs stored in metadata.json (consistency check only)
  compare.py run      : apply the checker to the container's outputs (raw_results.txt)"""
import ast, base64, json, os, sys
from collections import Counter
from pathlib import Path
from checkers import verdict

tree, work = Path(os.environ['TREE']), Path(os.environ['WORK_DIR'])
mode = sys.argv[1]
rows = json.loads((work / 'sample.json').read_text())['sample']


def as_bytes(s):
    """Recorded outputs are repr strings of bytes; anything else (e.g. an error marker) is returned as None."""
    try:
        v = ast.literal_eval(s)
    except (ValueError, SyntaxError, TypeError):
        return None
    return v if isinstance(v, bytes) else None


runs, compiled, env = {}, {}, {}
if mode == 'run':
    for line in (work / 'raw_results.txt').read_text().splitlines():
        p = line.split(' ')
        if p[0] == 'ENV':
            env[p[1]] = ' '.join(p[2:])
        elif p[0] == 'COMPILE':
            compiled[p[1]] = int(p[2])
        elif p[0] == 'RUN':
            runs[p[1], p[2], p[3]] = (int(p[4]), base64.b64decode(p[5] if len(p) > 5 else ''))
    if env.get('done') != '1' or 'fork' in (work / 'container_stderr.txt').read_text():  # crash notices are fine
        raise SystemExit('container run incomplete')

pairs, tally = [], Counter()
for r in rows:
    meta = json.loads(((tree / r['path']).parent / 'metadata.json').read_text())
    for suite in ('blackbox', 'whitebox'):
        tdir = tree / r['problem'] / 'tests' / suite
        for published, tests in ((True, meta[suite]['pass']), (False, meta[suite]['fail'])):
            for t in tests:
                raw = meta['output'][suite].get(t, [])
                rec = [as_bytes(s) for s in raw]
                ref, inp = (tdir / f'{t}.out').read_text(), (tdir / f'{t}.in').read_text()
                row = {'id': r['id'], 'problem': r['problem'], 'suite': suite, 'test': t, 'published_pass': published,
                       'recorded_n': len(raw), 'recorded_distinct': len(set(map(str, raw)))}
                rec_ok = {verdict(r['problem'], o, ref, inp) if o is not None else None for o in rec}
                row['recorded_verdicts'] = sorted(map(str, rec_ok))
                if mode == 'recorded':
                    row['match'] = rec_ok == {published}
                    if None in rec_ok:
                        row['non_bytes_markers'] = sorted({str(s)[:80] for s in raw if as_bytes(s) is None})
                else:
                    rc, out = runs.get((r['id'], suite, t), (None, None))
                    row['rc'] = rc
                    # The original runner uses check_output: a non-zero exit raises, i.e. the test fails.
                    text_ok = out is not None and rc not in (124, 137, 143) and verdict(r['problem'], out, ref, inp)
                    row['text_pass'], row['pass'] = text_ok, bool(text_ok and rc == 0)
                    row['match'] = row['pass'] == published
                    row['match_ignoring_exit_code'] = text_ok == published
                    row['same_output_as_recorded'] = out in rec
                    if not row['match']:
                        row['hint'] = ('not_run' if rc is None else 'exit_code_only' if text_ok == published else
                                       'checker_difference' if out in rec else 'output_differs_from_recorded')
                tally['match' if row['match'] else 'mismatch'] += 1
                pairs.append(row)
summary = {'mode': mode, 'env': env, 'programs': len(rows),
           'compiled_ok': sum(v == 0 for v in compiled.values()) if mode == 'run' else None,
           'pairs': len(pairs), **tally, 'mismatches': [p for p in pairs if not p['match']]}
if mode == 'run':
    summary['same_output_as_recorded'] = sum(p['same_output_as_recorded'] for p in pairs)
    summary['match_ignoring_exit_code'] = sum(p['match_ignoring_exit_code'] for p in pairs)
(work / f'compare_{mode}.json').write_text(json.dumps({'summary': summary, 'pairs': pairs}, indent=1))
print(json.dumps(summary, indent=1))
