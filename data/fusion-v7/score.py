"""Evaluate a submission locally against FusionBench-v7. Public prompts contain no baselines."""
from pathlib import Path
import argparse
import hashlib
import json
from metrics import strict_json
from baselines import predictors
from grade import parse, grade, precompute

ROOT = Path(__file__).resolve().parent


def submission(path):
    out = {}
    with path.open('rb') as stream:
        for line in stream:
            x = strict_json(line)
            if (
                not isinstance(x, dict)
                or x.keys() != {'id', 'response'}
                or not all(isinstance(v, str) for v in x.values())
                or x['id'] in out
            ):
                raise ValueError('expected unique id and raw response string')
            out[x['id']] = x['response']
    return out


def cases(folder, t):
    digest = hashlib.sha256()
    seen = set()
    rows = []
    with (folder / 'questions' / f'{t}.jsonl').open('rb') as qf, (folder / 'private' / f'{t}.jsonl').open('rb') as af:
        for x, y in zip(qf, af, strict=True):
            q, a = strict_json(x), strict_json(y)
            p = q['payload']
            idx = q['id']
            if idx in seen or a['id'] != idx or p['task'] != t or a['target'].keys() != p['query'].keys():
                raise ValueError('question mismatch')
            digest.update(x)
            digest.update(y)
            seen.add(idx)
            a.update(query=p['query'], forecast_s=p.get('forecast_s'), predictors=predictors(p))
            if 'prior' in a:
                a['predictors']['crossfit_prior'] = a['prior']
            precompute(t, a)
            rows.append(a)
    if not rows:
        raise ValueError('no questions')
    return rows, digest.hexdigest()


def evaluate(t, rows, answers):
    invalid = {}
    results = []
    for r in rows:
        idx = r['id']
        pred, err = parse(answers.pop(idx, None), r)
        if err:
            invalid[idx] = err
        results.append(dict(r, prediction=pred))
    return dict(
        n=len(rows),
        groups=len({r['group'] for r in rows}),
        coverage=1 - len(invalid) / len(rows),
        invalid=invalid,
        **grade(t, results),
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('answers', type=Path, nargs='+')
    cli.add_argument('--panel', choices=['core', 'pilot', 'ablation', 'matched', 'full'], default='core')
    cli.add_argument('--tasks', nargs='+')
    args = cli.parse_args()
    if len(args.answers) > 2:
        cli.error('supply one or two JSONL files')
    base = ROOT if args.panel == 'full' else ROOT / 'panels' / args.panel
    outputs = [submission(f) for f in args.answers]
    available = sorted(f.stem for f in (base / 'questions').glob('*.jsonl'))
    tasklist = args.tasks or available
    if not tasklist or len(tasklist) != len(set(tasklist)) or set(tasklist) - set(available):
        cli.error('unknown or duplicate tasks for panel')
    result = {}
    for t in tasklist:
        rows, h = cases(base, t)
        models = [evaluate(t, rows, o) for o in outputs]
        result[t] = dict(panel=args.panel, data_sha256=h, models=models)
        if len(models) == 2:
            result[t]['paired_difference'] = models[0]['score'] - models[1]['score']
    if any(outputs):
        cli.error('out-of-scope ids')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
