"""Download and verify the original 18 GitHub partitions at a fixed revision."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import sleep
from urllib.request import Request, urlopen

REVISION = 'bbde0d1a075082186c7e9de8a76aad6b5638aafc'
SOURCE = f'https://raw.githubusercontent.com/ishmeetkohli/youtubeDataAnalysis/{REVISION}/data'
ROOT = Path(__file__).resolve().parent / 'raw'


def checksum(path):
    with path.open('rb') as source:
        digest = sha256()
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def download(entry):
    expected_hash, name = entry
    target = ROOT / 'reference' / name
    if target.is_file() and checksum(target) == expected_hash:
        return f'{name} verified ({target.stat().st_size:,} bytes)'
    request = Request(f'{SOURCE}/{name}', headers={'User-Agent': 'YouTube-big-data-lab'})
    partial = target.with_suffix('.partial')
    for attempt in range(3):
        try:
            with urlopen(request, timeout=60) as response, partial.open('wb') as output:
                for block in iter(lambda: response.read(1024 * 1024), b''):
                    output.write(block)
            if checksum(partial) != expected_hash:
                raise ValueError(f'Unexpected bytes for {name}')
            partial.replace(target)
            return f'{name} downloaded and verified ({target.stat().st_size:,} bytes)'
        except (OSError, ValueError):
            if attempt == 2:
                raise
            sleep(2 ** attempt)


if __name__ == '__main__':
    (ROOT / 'reference').mkdir(parents=True, exist_ok=True)
    entries = [line.split() for line in (ROOT / 'reference.sha256').read_text(encoding='utf-8-sig').splitlines()]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for result in pool.map(download, entries):
            print(result, flush=True)
