import sys
from itertools import groupby

# Hadoop sorts mapper output by key. Combine only associative integer sums.
def key(line):
    return line.split('\t', 1)[0]

for group, lines in groupby(sys.stdin, key):
    totals = None
    for line in lines:
        values = list(map(int, line.rstrip('\n').split('\t', 1)[1].split(',')))
        if totals is None: totals = [0] * len(values)
        for i, value in enumerate(values): totals[i] += value
    print(group + '\t' + ','.join(map(str, totals)))
