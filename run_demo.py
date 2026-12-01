"""Run the 100,000-video category ranking demo using Hadoop, Pig and Spark."""
import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
from collections import Counter
from itertools import islice
from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter

from benchmarks.run import BENCHMARK, MODES, count_output, engine_command
from tests.compare_outputs import compare, load, ordered_totals

ROOT = Path(__file__).resolve().parent
RECORDS = 100_000
SUBSET = Path('data/processed/subsets/100000.tsv')
FULL = Path('data/processed/youtube.tsv')


def demo_input(run_dir):
    if SUBSET.is_file():
        return SUBSET
    if not FULL.is_file():
        raise FileNotFoundError(
            'Extract youtube-cleaned.zip or benchmark-and-hadoop-intermediates.zip '
            'from the case-study release at the project root.'
        )
    source = run_dir / 'input.tsv'
    with FULL.open('rb') as cleaned, source.open('wb') as subset:
        subset.writelines(islice(cleaned, RECORDS))
    return source


def expected_results(source):
    category_views = Counter()
    count = 0
    with source.open(encoding='utf-8') as stream:
        for count, line in enumerate(stream, 1):
            _, views, _, _, _, category, _ = line.rstrip('\n').split('\t')
            category_views[category] += int(views)
    if count != RECORDS:
        raise ValueError(f'{source} has {count:,} records. Expected {RECORDS:,}.')
    return {
        BENCHMARK: ordered_totals(category_views, 10),
        f'{BENCHMARK}_stage1': {(category,): views for category, views in category_views.items()},
    }


def run_demo():
    if not all(shutil.which(tool) for tool in ('java', 'hadoop', 'spark-submit')):
        raise RuntimeError('Project runtime missing. Run bash bootstrap.sh in Ubuntu first.')
    folder = Path('results/demo')
    folder.mkdir(parents=True, exist_ok=True)
    run_dir = Path(mkdtemp(prefix='run-', dir=folder))
    source = demo_input(run_dir)
    expected = expected_results(source)
    print(f'Input: {RECORDS:,} real videos from {source}', flush=True)
    print(f'Run folder: {run_dir}', flush=True)

    timings = {}
    for framework, mode in MODES.items():
        destination = run_dir / framework
        command = engine_command(framework, source, destination, BENCHMARK)
        log_path = run_dir / f'{framework}.log'
        print(f'Running {framework} ({mode})...', flush=True)
        with log_path.open('w', encoding='utf-8') as log:
            log.write('$ ' + shlex.join(command) + '\n')
            log.flush()
            start = perf_counter()
            status = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
            elapsed = perf_counter() - start
        if status.returncode:
            raise RuntimeError(f'{framework} exited with status {status.returncode}. See {log_path}.')
        for analysis, rows in expected.items():
            output = destination / analysis
            count_output(output)
            detail = compare(analysis, rows, load(output))
            if detail:
                raise ValueError(f'{framework} {analysis}: {detail}. See {log_path}.')
        timings[framework] = round(elapsed, 3)
        print(f'{framework}: matched in {elapsed:.2f} s', flush=True)

    ranking = [{'category': category, 'views': views}
               for (category,), views in expected[BENCHMARK].items()]
    summary = {'input': str(source), 'input_records': RECORDS, 'validation': 'MATCH',
               'elapsed_seconds': timings, 'top_categories': ranking}
    (run_dir / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print('\nTop categories by total views')
    for rank, row in enumerate(ranking, 1):
        print(f"{rank:>2}. {row['category']:<24} {row['views']:>14,}")
    print(f'\nAll three engines matched the independent totals and ranking.\nLogs and summary: {run_dir}')


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    if os.name == 'nt':
        return subprocess.call(['wsl.exe', '-d', 'Ubuntu', '--cd', str(ROOT),
                                '--exec', 'python3', 'run_demo.py'])
    os.chdir(ROOT)
    if os.environ.get('YOUTUBE_PROJECT') != str(ROOT):
        return subprocess.call(['bash', '-c', 'source ./activate.sh && exec python3 run_demo.py'])
    run_demo()
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(str(error))
