import sys
from itertools import groupby
from bisect import insort

# Keep only the best 1 rows per group; sort descending by metric, ascending by ID on ties.
for key, lines in groupby(sys.stdin, lambda s: s.split('\t',1)[0]):
    best = []
    for line in lines:
        _, item, score = line.rstrip('\n').split('\t')
        insort(best, (-int(score), item))
        if len(best) > 1: best.pop()
    for negative, item in best:
        score = -negative
        print(f'{key}\t{item}\t{score}')
