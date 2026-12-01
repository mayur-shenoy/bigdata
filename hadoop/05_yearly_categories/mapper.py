import sys

# Read one cleaned video per line and emit a grouping key and numeric value(s).
for line in sys.stdin:
    video, views, likes, dislikes, comments, category, year = line.rstrip('\n').split('\t')
    key = year + "|" + category
    values = [views]
    print(key + '\t' + ','.join(str(v) for v in values))
