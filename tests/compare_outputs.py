"""Validate all engine outputs against an independent pass over the cleaned TSV."""
import argparse
import csv
import heapq
import json
import math
from collections import Counter
from hashlib import sha256
from pathlib import Path

TOP = ['01_top_viewed', '02_top_liked', '03_top_disliked']
RANKED = {*TOP, '04_category_views', '05_yearly_categories'}
FRACTIONAL = {'07_average_views', '08_engagement'}
ENGINES = ('hadoop', 'pig', 'spark')


def read_rows(path):
    files = [path] if path.is_file() else sorted(path.glob('part-*'))
    if not files:
        raise FileNotFoundError(path)
    for file in files:
        with file.open(encoding='utf-8', newline='') as stream:
            yield from csv.reader(stream, delimiter='\t', quoting=csv.QUOTE_NONE)


def load(path, fractional=False):
    rows = {}
    for *key, value in read_rows(path):
        key = tuple(key)
        if key in rows:
            raise ValueError(f'Duplicate result key {key}: {path}')
        rows[key] = None if value in ('', 'NA') else (float(value) if fractional else int(value))
    return rows


def ordered_totals(totals, limit):
    return dict(((category,), views) for category, views in
                sorted(totals.items(), key=lambda row: (-row[1], row[0]))[:limit])


def reference(source, prefix_sizes=()):
    count, years, views, likes, yearly = [Counter() for _ in range(5)]
    best = [[] for _ in TOP]
    prefixes = {}
    digest = sha256()
    rows = 0
    with source.open('rb') as stream:
        for rows, line in enumerate(stream, 1):
            digest.update(line)
            video, raw_views, raw_likes, raw_dislikes, _, category, year = line.decode('utf-8').rstrip('\n').split('\t')
            scores = tuple(map(int, (raw_views, raw_likes, raw_dislikes)))
            views[category] += scores[0]
            likes[category] += scores[1]
            count[category] += 1
            years[year] += 1
            yearly[year, category] += scores[0]
            for heap, score in zip(best, scores):
                if len(heap) == 20 and score < heap[0][0]:
                    continue
                # Heap keeps the worst retained record first. Invert ASCII ID bytes for ties.
                candidate = (score, tuple(-ord(char) for char in video) + (0,), video)
                if len(heap) < 20:
                    heapq.heappush(heap, candidate)
                elif candidate > heap[0]:
                    heapq.heapreplace(heap, candidate)
            if rows in prefix_sizes:
                prefixes[rows] = (ordered_totals(views, 10), dict(((c,), v) for c, v in views.items()))

    expected = {}
    for name, heap in zip(TOP, best):
        expected[name] = {(video,): score for score, _, video in sorted(heap, key=lambda row: (-row[0], row[2]))}
    expected['04_category_views'] = ordered_totals(views, 10)
    expected['04_category_views_stage1'] = {(category,): number for category, number in views.items()}
    winners = {}
    for (year, category), number in sorted(yearly.items(), key=lambda row: (row[0][0], -row[1], row[0][1])):
        winners.setdefault(year, (category, number))
    expected['05_yearly_categories'] = {(year, category): number for year, (category, number) in winners.items()}
    expected['06_category_count'] = {(category,): number for category, number in count.items()}
    expected['07_average_views'] = {(category,): views[category] / number for category, number in count.items()}
    expected['08_engagement'] = {(category,): likes[category] / number if number else None for category, number in views.items()}
    expected['09_yearly_uploads'] = {(year,): number for year, number in years.items()}
    return expected, prefixes, rows, digest.hexdigest()


def compare(name, expected, actual):
    if expected.keys() != actual.keys():
        return f'Missing keys {list(expected.keys() - actual.keys())[:5]}, extra keys {list(actual.keys() - expected.keys())[:5]}'
    if name in RANKED and list(expected) != list(actual):
        return 'Ranking order differs'
    for key, value in expected.items():
        found = actual[key]
        if value is not None and found is not None and name in FRACTIONAL:
            matches = math.isclose(value, found, rel_tol=1e-12, abs_tol=5.1e-7)
        else:
            matches = value == found
        if not matches:
            return f'{key}: expected {value}, found {found}'
    return ''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('results', type=Path)
    parser.add_argument('--benchmark', action='store_true')
    args = parser.parse_args()
    if args.input.is_dir():
        files = sorted(args.input.glob('*.tsv'))
        if not files:
            raise FileNotFoundError(f'No reference TSVs in {args.input}')
        for path in files:
            fractional = path.stem in FRACTIONAL
            detail = compare(path.stem, load(path, fractional), load(args.results / path.stem, fractional))
            if detail:
                raise ValueError(f'{path.stem}: {detail}')
            print(path.stem, 'MATCH')
        return
    sizes = (100_000, 500_000, 1_000_000) if args.benchmark else ()
    expected, prefixes, records, digest = reference(args.input, sizes)
    audit = json.loads(args.input.with_suffix('.audit.json').read_text(encoding='utf-8'))
    if records != audit['accepted']:
        raise ValueError(f'Cleaned input and audit differ: {records}, {audit["accepted"]}')

    checks = []

    def check(engine, name, count, want, got):
        detail = compare(name, want, got)
        checks.append(dict(framework=engine, analysis=name, input_records=count, output_records=len(got),
                           status='FAIL' if detail else 'MATCH', detail=detail))
        print(f'{engine:6} {name:27} {count:>9,}  {checks[-1]["status"]} {detail}', flush=True)

    for engine in ENGINES:
        root = args.results / engine
        for name, want in expected.items():
            actual = load(root / name, name in FRACTIONAL)
            check(engine, name, records, want, actual)
        for name in ('06_category_count', '09_yearly_uploads'):
            count = sum(load(root / name).values())
            check(engine, f'record_count_from_{name[:2]}', records, {('records',): records}, {('records',): count})

    if args.benchmark:
        benchmark_root = args.results / 'benchmarks/outputs'
        prefixes[records] = (expected['04_category_views'], expected['04_category_views_stage1'])
        for size, targets in prefixes.items():
            label = 'full' if size == records else str(size)
            for engine in ENGINES:
                for name, want in zip(('04_category_views', '04_category_views_stage1'), targets):
                    check(engine, name, size, want, load(benchmark_root / label / engine / name))

    destination = args.results / 'validation'
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / 'checks.csv').open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(checks[0]))
        writer.writeheader()
        writer.writerows(checks)
    summary = {
        'cleaned_records': records, 'cleaned_sha256': digest, 'checks': len(checks),
        'matched': sum(row['status'] == 'MATCH' for row in checks),
        'failures': [row for row in checks if row['status'] == 'FAIL'],
        'numeric_rule': 'Exact integers, absolute tolerance 5.1e-7 and relative tolerance 1e-12 for ratios and averages.',
        'ranking_rule': 'Check both row order and values. Descending metric, then ascending video ID or category.',
        'includes_benchmark_outputs': args.benchmark,
    }
    (destination / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    if summary['failures']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
