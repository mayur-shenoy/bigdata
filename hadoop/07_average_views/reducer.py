import sys
from itertools import groupby

# Aggregate a sorted group; groupby also handles the last group.
def key(line):
    return line.split('\t', 1)[0]

for group, lines in groupby(sys.stdin, key):
    totals = None
    for line in lines:
        values = list(map(int, line.rstrip('\n').split('\t', 1)[1].split(',')))
        if totals is None: totals = [0] * len(values)
        for i, value in enumerate(values): totals[i] += value
    print(group + '\t' + (f"{totals[0] / totals[1]:.6f}" if totals[1] else "NA"))
