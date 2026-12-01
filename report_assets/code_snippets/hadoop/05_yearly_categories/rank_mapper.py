import sys
for line in sys.stdin:
    key, views = line.rstrip('\n').split('\t')
    year, category = key.split('|', 1)
    print(f'{year}\t{category}\t{views}')
