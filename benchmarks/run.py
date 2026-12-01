"""Run real engines and record elapsed time and output row counts."""
import argparse
import csv
import json
import os
import shlex
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FULL = Path('data/processed/youtube.tsv')
BENCHMARK = '04_category_views'
JOBS = [path.name for path in sorted((ROOT / 'hadoop').glob('[0-9][0-9]_*'))]
MODES = {'hadoop': 'Streaming LocalJobRunner', 'pig': 'MAPREDUCE / LocalJobRunner', 'spark': 'local[8]'}
CONFIG = {
    'hadoop': '3 concurrent local maps; 32 MiB splits; 2 aggregation reducers; 1 ranking reducer',
    'pig': 'Pig 0.18.0; Hadoop LocalJobRunner; 2.5 GB Java heap',
    'spark': 'PySpark 3.5.3; 4 GB driver; 32 shuffle partitions; adaptive execution',
}


def engine_command(framework, source, output, job=None):
    if framework == 'spark':
        temp_dir = os.environ.get('TMPDIR', '/tmp')
        command = [
            'spark-submit', '--master', 'local[8]', '--driver-memory', '4g',
            '--driver-java-options', f'-Djava.io.tmpdir={temp_dir}',
            '--conf', 'spark.sql.shuffle.partitions=32',
            '--conf', f'spark.local.dir={temp_dir}/spark',
            'spark/analysis.py', str(source), str(output),
        ]
        if job:
            command += ['--job', job]
        return command
    script, mode = ('hadoop/run_hadoop.sh', 'local') if framework == 'hadoop' else ('pig/run_all.sh', 'mapreduce')
    command = ['bash', script, str(source), str(output), mode]
    return command + [job] if job else command


def subsets():
    """Prepare common, nested prefixes with byte-for-byte copies of cleaned records."""
    folder = Path('data/processed/subsets')
    folder.mkdir(parents=True, exist_ok=True)
    sizes = (100_000, 500_000, 1_000_000)
    inputs = [folder / f'{size}.tsv' for size in sizes]
    if not all(path.is_file() for path in inputs):
        from contextlib import ExitStack
        with FULL.open('rb') as source, ExitStack() as stack:
            outputs = [stack.enter_context(path.with_suffix('.partial').open('wb')) for path in inputs]
            for record, line in enumerate(source):
                if record == sizes[-1]:
                    break
                for size, output in zip(sizes, outputs):
                    if record < size:
                        output.write(line)
            else:
                if record + 1 < sizes[-1]:
                    raise ValueError('Full dataset is too short for the requested prefixes')
        for path in inputs:
            path.with_suffix('.partial').replace(path)
    return dict(zip(map(str, sizes), inputs))


def count_output(directory):
    files = sorted(directory.glob('part-*'))
    if not files or not (directory / '_SUCCESS').exists():
        raise RuntimeError(f'Missing successful output: {directory}')
    records = 0
    for file in files:
        with file.open('rb') as source:
            records += sum(1 for _ in source)
    return records


def run(framework, experiment, size, source, input_rows, job=None):
    tag = job or 'suite'
    timing = Path('results/benchmarks/runs') / f'{experiment}-{size}-{framework}-{tag}.json'
    if timing.exists():
        return
    output = Path('results') / framework if experiment == 'full_suite' else (
        Path('results/benchmarks/outputs') / size / framework
    )
    log_dir = Path('results/logs') if experiment == 'full_suite' else Path('results/benchmarks/logs') / size
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f'{framework}-{tag}.log'
    timing.parent.mkdir(parents=True, exist_ok=True)
    command = engine_command(framework, source, output, job)
    print(f'{experiment} {size} {framework} {tag}', flush=True)
    with log_path.open('w', encoding='utf-8') as log:
        log.write('$ ' + shlex.join(command) + '\n')
        log.flush()
        start = time.perf_counter()
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        elapsed = time.perf_counter() - start
    jobs = [job] if job else JOBS
    output_counts = {name: count_output(output / name) for name in jobs}
    common = {
        'experiment': experiment, 'framework': framework, 'input_records': input_rows,
        'input_bytes': source.stat().st_size, 'execution_mode': MODES[framework],
        'configuration': CONFIG[framework], 'log': str(log_path),
    }
    rows = [{
        **common, 'analysis': tag, 'timing_scope': 'process wall time',
        'elapsed_seconds': round(elapsed, 3), 'output_records': sum(output_counts.values()),
    }]
    if framework == 'spark':
        for line in log_path.read_text(encoding='utf-8').splitlines():
            if line.startswith('TIMING\t'):
                _, name, seconds = line.split('\t')
                rows.append({
                    **common, 'analysis': name, 'timing_scope': 'in application',
                    'elapsed_seconds': float(seconds), 'output_records': output_counts.get(name, ''),
                    'configuration': common['configuration'] + ('; full-suite cache' if not job else '; cold query'),
                })
    timing.write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    print(f'{framework} {tag} {elapsed:.2f} s', flush=True)


def export_csv():
    target = Path('results/benchmarks/performance.csv')
    rows = []
    for file in sorted(target.parent.joinpath('runs').glob('*.json')):
        rows.extend(json.loads(file.read_text(encoding='utf-8')))
    if rows:
        with target.open('w', newline='', encoding='utf-8') as output:
            writer = csv.DictWriter(output, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment', choices=('full_suite', 'single_query', 'export'))
    parser.add_argument('--framework', choices=(*MODES, 'all'), default='all')
    parser.add_argument('--size', choices=('100000', '500000', '1000000', 'full', 'all'), default='all')
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.experiment == 'export':
        export_csv()
        return
    audit = json.loads(FULL.with_suffix('.audit.json').read_text(encoding='utf-8'))
    frameworks = MODES if args.framework == 'all' else [args.framework]
    if args.experiment == 'full_suite':
        for framework in frameworks:
            for job in [None] if framework == 'spark' else JOBS:
                run(framework, args.experiment, 'full', FULL, audit['accepted'], job)
    else:
        inputs = {'full': FULL}
        if args.size != 'full':
            inputs = {**subsets(), **inputs}
        for size, source in inputs.items():
            if args.size in ('all', size):
                for framework in frameworks:
                    run(framework, args.experiment, size, source,
                        audit['accepted'] if size == 'full' else int(size), BENCHMARK)
    export_csv()


if __name__ == '__main__':
    main()
