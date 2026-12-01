"""Validate historical YouTube metadata and write the common headerless TSV."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

RAW_FIELDS = ('video_id', 'views', 'likes', 'dislikes', 'comments', 'category', 'published_date')
CLEAN_FIELDS = (*RAW_FIELDS[:-1], 'year')
MISSING = {'', 'na', 'null', 'none', 'nan', 'n/a'}
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]+')
PART = re.compile(r'part-\d{5}')


def read_rows(path, delimiter):
    with path.open(encoding='utf-8-sig', newline='') as source:
        if PART.fullmatch(path.name) and delimiter == '\t':
            # Reference partitions contain literal tab-separated fields with one record per line.
            for line in source:
                yield line.rstrip('\r\n').split('\t')
        else:
            yield from csv.reader(source, delimiter=delimiter)


def publication_year(value, max_year):
    if re.fullmatch(r'\d{4}', value):
        year = int(value)
    elif len(value) == 10:
        year = date.fromisoformat(value).year
    else:
        year = datetime.fromisoformat(value.replace('Z', '+00:00')).year
    if not 2005 <= year <= max_year:
        raise ValueError('publication year out of range')
    return year


def clean(source, output, delimiter, evidence=False):
    paths = (
        sorted(p for p in source.iterdir() if p.is_file() and
               (PART.fullmatch(p.name) or p.suffix.lower() in ('.csv', '.tsv', '.txt')))
        if source.is_dir() else [source]
    )
    if not paths:
        raise ValueError('No input files found')
    output.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    duplicate_ids = set()
    counts = dict(read=0, accepted=0, invalid=0, duplicate=0, headers=0)
    missing = dict.fromkeys(RAW_FIELDS, 0)
    rejected = Counter()
    categories = Counter()
    years = Counter()
    raw_preview, cleaned_preview, duplicate_preview, files = [], [], [], []
    max_year = date.today().year
    temporary = output.with_suffix(output.suffix + '.partial')
    with temporary.open('w', encoding='utf-8', newline='') as out:
        for path in paths:
            file_rows = 0
            for line_number, row in enumerate(read_rows(path, delimiter), 1):
                if line_number == 1 and row and re.sub(r'[^a-z]', '', row[0].lower()) in ('videoid', 'id'):
                    counts['headers'] += 1
                    continue
                counts['read'] += 1
                file_rows += 1
                if len(raw_preview) < 10:
                    raw_preview.append(row)
                row = [value.strip() for value in row]
                if len(row) != len(RAW_FIELDS):
                    rejected['wrong_field_count'] += 1
                    continue
                field_missing = False
                for field, value in zip(RAW_FIELDS, row):
                    if value.lower() in MISSING:
                        missing[field] += 1
                        field_missing = True
                if field_missing:
                    rejected['missing_value'] += 1
                    continue

                video, views, likes, dislikes, comments, category, published = row
                if not VIDEO_ID.fullmatch(video) or any(char in category for char in '\t\r\n'):
                    rejected['invalid_video_id_or_category'] += 1
                    continue
                try:
                    numbers = [int(value) for value in (views, likes, dislikes, comments)]
                    if min(numbers) < 0 or max(numbers) > 2**63 - 1:
                        raise ValueError('count out of range')
                except ValueError:
                    rejected['invalid_engagement_count'] += 1
                    continue
                try:
                    year = publication_year(published, max_year)
                except ValueError:
                    rejected['invalid_publication_date'] += 1
                    continue

                if video in seen:
                    counts['duplicate'] += 1
                    duplicate_ids.add(video)
                    if len(duplicate_preview) < 10:
                        duplicate_preview.append([path.name, line_number, *row])
                    continue
                seen.add(video)
                category = ' '.join(category.split())
                categories[category] += 1
                years[year] += 1
                cleaned = [video, *numbers, category, year]
                out.write('\t'.join(map(str, cleaned)) + '\n')
                counts['accepted'] += 1
                if len(cleaned_preview) < 10:
                    cleaned_preview.append(cleaned)
            files.append({'name': path.name, 'bytes': path.stat().st_size, 'records': file_rows})

    counts['invalid'] = sum(rejected.values())
    if not counts['accepted']:
        temporary.unlink()
        raise ValueError('No accepted rows; verify delimiter and schema')
    temporary.replace(output)
    audit = {
        **counts,
        'distinct_duplicate_ids': len(duplicate_ids),
        'missing_by_field': missing,
        'missing_count_scope': 'Rows with exactly seven fields, excluding headers',
        'rejected_by_reason': dict(rejected),
        'raw_bytes': sum(file['bytes'] for file in files),
        'cleaned_bytes': output.stat().st_size,
        'raw_schema': RAW_FIELDS,
        'cleaned_schema': dict(zip(CLEAN_FIELDS, ('string', 'int64', 'int64', 'int64', 'int64', 'string', 'int32'))),
        'delimiter': 'tab' if delimiter == '\t' else 'comma',
        'duplicate_policy': 'First valid row in filename and row order. Cumulative counts are never added across duplicate observations.',
        'publication_year_range': [min(years), max(years)],
        'categories': dict(sorted(categories.items())),
        'files': files,
    }
    output.with_suffix('.audit.json').write_text(json.dumps(audit, indent=2) + '\n', encoding='utf-8')
    if evidence:
        for name, header, rows in (
            ('raw_preview', RAW_FIELDS, raw_preview),
            ('cleaned_preview', CLEAN_FIELDS, cleaned_preview),
            ('duplicate_preview', ('partition', 'line_number', *RAW_FIELDS), duplicate_preview),
        ):
            with output.with_suffix(f'.{name}.tsv').open('w', encoding='utf-8', newline='') as preview:
                writer = csv.writer(preview, delimiter='\t', lineterminator='\n')
                writer.writerow(header)
                writer.writerows(rows)
    print(json.dumps(audit, indent=2))
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--delimiter', choices=['comma', 'tab'], default='comma')
    parser.add_argument('--evidence', action='store_true')
    args = parser.parse_args()
    clean(args.source, args.output, ',' if args.delimiter == 'comma' else '\t', args.evidence)
