"""Build the academic evidence archive from validated framework outputs."""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from itertools import islice
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path('report_assets')
RESULTS = Path('results')
LOGS = RESULTS / 'logs'
BENCH = RESULTS / 'benchmarks'
ENGINES = {'hadoop': 'Hadoop Streaming', 'pig': 'Apache Pig', 'spark': 'PySpark'}
JOBS = [path.name for path in sorted((ROOT / 'hadoop').glob('[0-9][0-9]_*'))]


def write_text(path, value):
    path.write_text(value.strip() + '\n', encoding='utf-8')


def copy(path, destination):
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, destination / path.name)


def merge_parts(folder, destination, limit=None):
    files = sorted(folder.glob('part-*'))
    if not files:
        raise FileNotFoundError(folder)
    with destination.open('wb') as out:
        for file in files:
            with file.open('rb') as source:
                if limit is None:
                    shutil.copyfileobj(source, out)
                else:
                    for line in islice(source, limit):
                        out.write(line)
                        limit -= 1


def package_outputs():
    for engine in ENGINES:
        target = ASSETS / engine
        for job in [*JOBS, '04_category_views_stage1']:
            merge_parts(RESULTS / engine / job, target / f'{job}.tsv')
        for log in LOGS.glob(f'{engine}-*.log'):
            copy(log, target / 'logs')
    merge_parts(RESULTS / 'hadoop/05_yearly_categories_stage1',
                ASSETS / 'hadoop/05_yearly_categories_stage1.tsv')
    for job in JOBS[:3]:
        merge_parts(RESULTS / 'hadoop' / f'{job}_stage1',
                    ASSETS / 'hadoop' / f'{job}_stage1_preview.tsv', 15)
    with Path('data/processed/youtube.tsv').open('rb') as source:
        preview = b''.join(islice(source, 10))
    mapper = subprocess.run([sys.executable, 'hadoop/04_category_views/mapper.py'],
                            input=preview, capture_output=True, check=True)
    (ASSETS / 'hadoop/04_mapper_preview.tsv').write_bytes(mapper.stdout)
    write_text(ASSETS / 'hadoop/evidence_notes.md', """
The stage 1 files contain reducer outputs from actual Hadoop jobs. The top-video stage 1 files show the
first 15 lines. Full intermediate data remains in the workspace. The category-view mapper preview runs
the submitted mapper on ten cleaned real records to illustrate what enters the shuffle.
""")


def hadoop_counters():
    names = ['Map input records', 'Map output records', 'Combine input records', 'Combine output records',
             'Reduce input records', 'Reduce output records', 'Spilled Records']
    with (ASSETS / 'hadoop/job_counters.csv').open('w', encoding='utf-8', newline='') as output:
        writer = csv.writer(output)
        writer.writerow(['analysis', 'stage', 'job_id', *names])
        for job in JOBS:
            log = (LOGS / f'hadoop-{job}.log').read_text(encoding='utf-8')
            stages = re.split(r'^Hadoop \S+ stage [12]$', log, flags=re.M)[1:]
            expected_stages = 2 if (ROOT / 'hadoop' / job / 'rank_mapper.py').exists() else 1
            if len(stages) != expected_stages:
                raise ValueError(f'Unexpected number of Hadoop stages for {job}')
            for index, stage in enumerate(stages, 1):
                success = re.search(r'Job (job_\S+) completed successfully', stage)
                if not success:
                    raise ValueError(f'Missing completed Hadoop job: {job} stage {index}')
                counters = stage[success.end():]
                values = dict(re.findall(r'^\s+([\w ]+)=(\d+)$', counters, flags=re.M))
                writer.writerow([job, index, success.group(1), *(values.get(key, '') for key in names)])


def benchmark_table():
    with (BENCH / 'performance.csv').open(encoding='utf-8', newline='') as stream:
        rows = [row for row in csv.DictReader(stream)
                if row['experiment'] == 'single_query' and row['timing_scope'] == 'process wall time']
    timings = {}
    for row in rows:
        timings.setdefault(int(row['input_records']), {})[row['framework']] = float(row['elapsed_seconds'])
    if len(timings) != 4 or any(set(entries) != set(ENGINES) for entries in timings.values()):
        raise ValueError('Missing comparable benchmark timings')
    lines = ['| Input records | Hadoop Streaming (s) | Apache Pig (s) | PySpark (s) |',
             '| ---: | ---: | ---: | ---: |']
    for size, elapsed in sorted(timings.items()):
        lines.append(f'| {size:,} | ' + ' | '.join(f'{elapsed[engine]:.2f}' for engine in ENGINES) + ' |')
    return '\n'.join(lines), timings


def result(job):
    with (ASSETS / 'spark' / f'{job}.tsv').open(encoding='utf-8', newline='') as stream:
        return list(csv.reader(stream, delimiter='\t'))


def findings(audit, validation, table, timings):
    rankings = []
    for name, label in zip(JOBS[:3], ('views', 'likes', 'historical dislikes')):
        leader, metric = result(name)[0]
        rankings.append(f'- `{leader}` led the ranking by {label} with {int(metric):,}.')
    ranked_views = sorted(((c, int(n)) for c, n in result('04_category_views_stage1')), key=lambda row: -row[1])
    population = {category: int(count) for category, count in result('06_category_count')}
    average = max(((c, float(n)) for c, n in result('07_average_views')), key=lambda row: row[1])
    ratios = [(c, float(n)) for c, n in result('08_engagement') if n]
    ratio = max(ratios, key=lambda row: row[1])
    large_ratio = max((row for row in ratios if population[row[0]] >= 100_000), key=lambda row: row[1])
    uploads = {int(year): int(count) for year, count in result('09_yearly_uploads')}
    peak = max(uploads, key=uploads.get)
    winners = result('05_yearly_categories')
    music = [row for row in winners if row[1] == 'Music']
    music_peak = max(music, key=lambda row: int(row[2]))
    top_category, top_views = ranked_views[0]
    total_views = sum(number for _, number in ranked_views)
    most_videos = max(population, key=population.get)
    rank_text = '\n'.join(rankings)
    fast = [min(timings[size], key=timings[size].get) for size in sorted(timings)]
    if len(set(fast)) == 1:
        fastest = f'{ENGINES[fast[0]]} had the shortest observed time at all four measured sizes.'
    else:
        fastest = 'The fastest framework varied with input size. ' + ', '.join(
            f'{size:,} videos ({ENGINES[engine]})' for size, engine in zip(sorted(timings), fast)) + '.'
    write_text(ASSETS / 'findings.md', f"""
# Findings

The corpus contains {audit['accepted']:,} distinct videos across {len(population)} categories and publication
years {min(uploads)}–{max(uploads)}. All {validation['matched']} checks matched, including the benchmark outputs.

## Video rankings

{rank_text}

## Categories

- **Total views**. {top_category} led with {top_views:,} of the corpus’s {total_views:,} views
  ({top_views / total_views:.1%}). {ranked_views[1][0]} was second with {ranked_views[1][1]:,}.
- **Video count**. {most_videos} led with {population[most_videos]:,} videos,
  or {population[most_videos] / audit['accepted']:.1%} of the corpus.
- **Average views**. {average[0]} led with {average[1]:,.0f} views per video across {population[average[0]]:,} videos.
- **Weighted engagement**. {ratio[0]} led with {ratio[1]:.2%} on {population[ratio[0]]:,} videos.
  Among categories with at least 100,000 videos, {large_ratio[0]} led at {large_ratio[1]:.2%} on
  {population[large_ratio[0]]:,} videos. The small Movies category can be sensitive to a few observations.

## Publication years

- **Category popularity**. Music led {len(music)} of {len(winners)} annual cohorts. Its largest annual cohort
  by cumulative views was {music_peak[0]} at {int(music_peak[2]):,} views.
- **Upload distribution**. The largest cohort was {peak} with {uploads[peak]:,} videos. Only {uploads[2016]}
  video appears in 2016 and {uploads[2017]} in 2017. This sparse tail limits year-to-year comparisons.

The original corpus was sampled through YouTube-8M IDs and the YouTube API. The source gives no exact
collection dates. The annual view figures are cumulative counts for videos published in each year.
[Original dataset methodology](https://github.com/ishmeetkohli/youtubeDataAnalysis)

## Performance and scalability

{table}

{fastest} Each value is one end-to-end measurement of the category-total and top-ten workload on this
WSL2 machine. Process startup and result writes are included.
""")


def execution_summary(audit, validation, table):
    write_text(ASSETS / 'execution_summary.md', f"""
# Execution summary

The project processed the original YouTube dataset on 1 December 2026 with Ubuntu 24.04.4 LTS under
WSL2. Linux exposed 12 logical CPUs and 9.6 GiB RAM on the AMD Ryzen 5 5600H workstation. Runtime
artifacts, data, scratch space and outputs are in the project on D:.

| Component | Executed configuration |
| --- | --- |
| Python and Java | Python 3.12.3 and Eclipse Temurin 17.0.21.1 |
| Hadoop | Hadoop 3.5.0 Streaming JAR, LocalJobRunner, `file:///` |
| Hadoop tasks | Up to 3 concurrent local maps, 32 MiB input splits, 2 aggregation reducers, 1 ranking reducer |
| Pig | Pig 0.18.0 with `-x mapreduce`, LocalJobRunner, 2.5 GB Java heap |
| Spark | PySpark 3.5.3 with `local[8]`, a 4 GB driver and 32 shuffle partitions |
| Charts | Matplotlib 3.11.2, PNG at 300 DPI |

Java and Hadoop were copied from the existing lab runtime. Pig used the Maven binary with the shaded
RoaringBitmap and Commons Collections dependencies. HDFS and YARN were outside the local-mode experiment.
Recorded logs include the Hadoop job counters, Pig's compiled job DAGs, and Spark aggregate excerpts and RDD cross-check.

## Dataset and validation

- **Original**. {audit['read']:,} records, {audit['raw_bytes']:,} bytes and 18 published partitions.
- **Cleaned**. {audit['accepted']:,} records and {audit['cleaned_bytes']:,} bytes. Zero missing, duplicate or rejected rows.
- **Cleaned SHA-256**. `{validation['cleaned_sha256']}`
- **Checks**. {validation['matched']} of {validation['checks']} checks matched. The full suite includes all
  nine analyses, all category view totals and record counts from both category and year aggregates.
  The benchmark checks cover full category totals and top-ten order at every input size.

## Reproduction commands

```bash
source activate.sh
python data/download_reference.py
python preprocessing/clean_data.py data/raw/reference data/processed/youtube.tsv --delimiter tab --evidence
python benchmarks/run.py full_suite --framework hadoop
python benchmarks/run.py full_suite --framework pig
python benchmarks/run.py full_suite --framework spark
python benchmarks/run.py single_query
python tests/compare_outputs.py data/processed/youtube.tsv results --benchmark
python visualization/generate_charts.py results/spark results/charts --benchmarks results/benchmarks/performance.csv
python report/make_assets.py
```

The raw partitions were retrieved from the pinned GitHub revision and verified with the download script.
Engine and benchmark logs record the individual commands and their actual output.

## Completed performance experiment

Job 04 ran serially on the same nested prefixes and full dataset. Each fresh process wrote both
the complete category totals and the ordered top ten. The wall times include startup and writes. Spark
also reports session startup and application-phase timings. The full analytical run is recorded separately
in the CSV. The operating system's cache was warm from prior work and each framework/size has one trial.

{table}

The archive contains analytical outputs, representative Hadoop intermediate data, charts, source snippets,
dataset previews, preprocessing audit, validation and readable terminal transcripts. The bulk raw and
cleaned datasets are available in the project workspace.
""")


def main():
    os.chdir(ROOT)
    audit = json.loads(Path('data/processed/youtube.audit.json').read_text(encoding='utf-8'))
    validation = json.loads((RESULTS / 'validation/summary.json').read_text(encoding='utf-8'))
    if validation['failures'] or not validation['includes_benchmark_outputs']:
        raise ValueError('Successful full and benchmark validation is required')
    for folder in ('dataset_previews', 'preprocessing', 'hadoop', 'pig', 'spark', 'charts', 'benchmarks', 'code_snippets'):
        (ASSETS / folder).mkdir(parents=True, exist_ok=True)
    for name in ('raw_preview', 'cleaned_preview', 'duplicate_preview'):
        copy(Path(f'data/processed/youtube.{name}.tsv'), ASSETS / 'dataset_previews')
    for path in ('data/processed/youtube.audit.json', 'data/raw/reference.sha256', 'results/logs/preprocessing.log',
                 'results/logs/download-verification.log', 'results/logs/environment.log', 'results/logs/sample-tests.log'):
        copy(Path(path), ASSETS / 'preprocessing')
    package_outputs()
    hadoop_counters()
    charts = sorted((RESULTS / 'charts').glob('*.png'))
    if len(charts) != 11:
        raise ValueError('Missing report charts')
    for path in charts:
        copy(path, ASSETS / 'charts')
    for path in [BENCH / 'performance.csv', LOGS / 'scalability-run.log', LOGS / 'validation.log',
                 RESULTS / 'validation/checks.csv', RESULTS / 'validation/summary.json']:
        copy(path, ASSETS / 'benchmarks')
    shutil.copytree(BENCH / 'logs', ASSETS / 'benchmarks/logs', dirs_exist_ok=True)
    for folder in ('preprocessing', 'hadoop/04_category_views', 'hadoop/05_yearly_categories', 'pig', 'spark'):
        for path in Path(folder).glob('*'):
            if path.suffix in ('.py', '.pig'):
                copy(path, ASSETS / 'code_snippets' / folder)
    table, timings = benchmark_table()
    write_text(ASSETS / 'benchmarks/timings.md', '# Category-view benchmark\n\n' + table)
    findings(audit, validation, table, timings)
    execution_summary(audit, validation, table)

    with ZipFile('report_assets.zip', 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(ASSETS.rglob('*')):
            if path.is_file():
                archive.write(path, path.as_posix())
    with ZipFile('report_assets.zip') as archive:
        invalid = archive.testzip()
        if invalid:
            raise ValueError(f'Damaged entry: {invalid}')
        print(f'{len(archive.namelist())} verified entries in report_assets.zip')


if __name__ == '__main__':
    main()
