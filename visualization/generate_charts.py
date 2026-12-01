"""Export publication-ready charts from engine result TSVs and measured benchmarks."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator, PercentFormatter

INK = '#172b3a'
PALETTE = ('#217476', '#3c6296', '#b56a43', '#8063a0', '#6a7c4b', '#a14f66')
ENGINES = ('hadoop', 'pig', 'spark')
ENGINE_LABEL = {'hadoop': 'Hadoop Streaming', 'pig': 'Apache Pig', 'spark': 'PySpark'}
ENGINE_COLOR = dict(zip(ENGINES, PALETTE))
SOURCE = 'Historical YouTube metadata · YouTube-8M IDs and YouTube API · 5.07 million videos'


def number(value, _=None):
    for scale, suffix in ((1e9, 'B'), (1e6, 'M'), (1e3, 'K')):
        if abs(value) >= scale:
            return f'{value / scale:.3g}{suffix}'
    return f'{value:,.3g}'


def read_rows(root, job):
    report_file = root / f'{job}.tsv'
    targets = [report_file] if report_file.is_file() else sorted((root / job).glob('part-*'))
    if not targets:
        raise FileNotFoundError(root / job)
    rows = []
    for path in targets:
        with path.open(encoding='utf-8', newline='') as stream:
            rows.extend(csv.reader(stream, delimiter='\t'))
    return rows


def finish(fig, ax, title, subtitle, axis, destination):
    ax.set_title(title, loc='left', pad=16, fontweight='bold')
    ax.grid(axis=axis, color='#dce5e8', linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color('#ced8dd')
    ax.tick_params(length=0, pad=6)
    fig.text(0.025, 0.022, subtitle, fontsize=8, color='#536975')
    fig.tight_layout(rect=(0.005, 0.057, 0.995, 0.985))
    fig.savefig(destination, dpi=300, facecolor='white')
    plt.close(fig)


def bars(root, output, name, title, xlabel, label, percentage=False):
    rows = [(key, float(value)) for key, value in read_rows(root, name) if value not in ('NA', '')]
    rows.sort(key=lambda row: (-row[1], row[0]))
    keys, values = zip(*rows)
    fig, ax = plt.subplots(figsize=(10, max(3.6, len(keys) * 0.34 + 1.55)))
    rectangles = ax.barh(keys, values, color=PALETTE[0], height=0.7)
    ax.invert_yaxis()
    ax.set_xlabel(xlabel)
    ax.set_xlim(0, max(values) * 1.18 if max(values) else 1)
    formatter = PercentFormatter(1, decimals=1) if percentage else FuncFormatter(number)
    ax.xaxis.set_major_formatter(formatter)
    display = [f'{v:.2%}' if percentage else number(v) for v in values]
    ax.bar_label(rectangles, labels=display, padding=5, fontsize=8)
    finish(fig, ax, title, label, 'x', output / f'{name}.png')


def plot_years(root, output, label):
    name = '09_yearly_uploads'
    data = sorted((int(year), int(count)) for year, count in read_rows(root, name))
    years, videos = zip(*data)
    fig, ax = plt.subplots(figsize=(10, 4.7))
    ax.plot(years, videos, marker='o', color=PALETTE[0], linewidth=2)
    ax.fill_between(years, videos, color=PALETTE[0], alpha=0.12)
    ax.set_xticks(years)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(FuncFormatter(number))
    ax.set_ylabel('Videos in the corpus')
    ax.set_xlabel('Publication year')
    finish(fig, ax, 'Video uploads by publication year', label, 'y', output / f'{name}.png')


def plot_winners(root, output, label):
    name = '05_yearly_categories'
    rows = sorted(read_rows(root, name))
    categories = sorted({row[1] for row in rows})
    colors = {category: PALETTE[i % len(PALETTE)] for i, category in enumerate(categories)}
    years, winners, totals = zip(*rows)
    values = [int(total) for total in totals]
    fig, ax = plt.subplots(figsize=(10, 6.3))
    rectangles = ax.barh(years, values, color=[colors[winner] for winner in winners], height=0.7)
    ax.bar_label(rectangles, labels=[f'{category} · {number(total)}' for category, total in zip(winners, values)],
                 padding=6, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlim(0, max(values) * 1.36)
    ax.xaxis.set_major_formatter(FuncFormatter(number))
    ax.set_xlabel('Cumulative views of videos published in each year')
    ax.set_ylabel('Publication year')
    finish(fig, ax, 'Most viewed category in each publication year', label, 'x', output / f'{name}.png')


def plot_benchmarks(path, output):
    with path.open(encoding='utf-8', newline='') as stream:
        timings = defaultdict(dict)
        for row in csv.DictReader(stream):
            if row['experiment'] == 'single_query' and row['timing_scope'] == 'process wall time':
                timings[row['framework']][int(row['input_records'])] = float(row['elapsed_seconds'])
    if not timings:
        raise ValueError('No comparable single-query timing rows found')
    full_size = max(size for points in timings.values() for size in points)
    engines = [engine for engine in ENGINES if full_size in timings[engine]]

    fig, ax = plt.subplots(figsize=(9, 3.8))
    values = [timings[engine][full_size] for engine in engines]
    rectangles = ax.barh([ENGINE_LABEL[engine] for engine in engines], values,
                         color=[ENGINE_COLOR[engine] for engine in engines], height=0.6)
    ax.bar_label(rectangles, labels=[f'{value:.2f} s' for value in values], padding=6)
    ax.invert_yaxis()
    ax.set_xlim(0, max(values) * 1.23)
    ax.set_xlabel('End-to-end elapsed time (seconds)')
    subtitle = 'Top categories by total views · one run per framework · WSL2 local execution'
    finish(fig, ax, f'Framework execution time on {full_size:,} videos', subtitle, 'x',
           output / '10_framework_execution_time.png')

    fig, ax = plt.subplots(figsize=(9, 5.1))
    for engine in ENGINES:
        points = sorted(timings[engine].items())
        if points:
            x, y = zip(*points)
            ax.plot(x, y, '-o', color=ENGINE_COLOR[engine], label=ENGINE_LABEL[engine], linewidth=2)
    sizes = sorted({size for points in timings.values() for size in points})
    ax.set_xscale('log')
    ax.set_xticks(sizes, [number(size) for size in sizes])
    ax.tick_params(axis='x', which='minor', length=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=7))
    ax.set_ylim(bottom=0)
    ax.set_xlabel('Input videos (log scale)')
    ax.set_ylabel('End-to-end elapsed time (seconds)')
    ax.legend(frameon=False, loc='best')
    finish(fig, ax, 'Scalability of the category-view analysis', subtitle, 'y', output / '11_scalability.png')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--benchmarks', type=Path)
    parser.add_argument('--label', default=SOURCE)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK,
                         'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK})
    for name, title, axis in [
        ('01_top_viewed', 'Top 20 videos by views', 'Cumulative views'),
        ('02_top_liked', 'Top 20 videos by likes', 'Cumulative likes'),
        ('03_top_disliked', 'Top 20 videos by dislikes', 'Historical cumulative dislikes'),
        ('04_category_views', 'Top categories by total views', 'Cumulative views'),
        ('06_category_count', 'Video count by category', 'Videos in the corpus'),
        ('07_average_views', 'Average views per video by category', 'Cumulative views per video'),
        ('08_engagement', 'Weighted like-to-view ratio by category', 'Total likes ÷ total views'),
    ]:
        bars(args.results, args.output, name, title, axis, args.label, percentage=name == '08_engagement')
    plot_winners(args.results, args.output, args.label)
    plot_years(args.results, args.output, args.label)
    if args.benchmarks:
        plot_benchmarks(args.benchmarks, args.output)


if __name__ == '__main__':
    main()
