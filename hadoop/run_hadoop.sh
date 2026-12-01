#!/usr/bin/env bash
set -euo pipefail
# Usage: bash hadoop/run_hadoop.sh INPUT OUTPUT [local|hdfs] [JOB]
input=$1
output=${2%/}
mode=${3:-local}
selected=${4:-}
root=$(cd "$(dirname "$0")" && pwd -L)
if [[ -n ${YOUTUBE_RUN_ROOT:-} ]]; then root="$YOUTUBE_RUN_ROOT/hadoop"; fi
: "${HADOOP_HOME:?Set HADOOP_HOME first}"
jar=$(find "$HADOOP_HOME/share/hadoop/tools/lib" -name 'hadoop-streaming-*.jar' -print -quit)
[[ -n "$jar" ]] || { echo 'Streaming JAR missing'; exit 1; }
opts=()
if [[ "$mode" == local ]]; then
  opts=(-D mapreduce.framework.name=local -D fs.defaultFS=file:/// \
        -D mapreduce.input.fileinputformat.split.maxsize=33554432)
  input=$(realpath "$input")
  output=$(realpath -m "$output")
elif [[ "$mode" != hdfs ]]; then
  echo 'Usage: run_hadoop.sh INPUT OUTPUT [local|hdfs] [JOB]' >&2
  exit 2
fi
[[ -z "$selected" || -f "$root/$selected/mapper.py" ]] || { echo 'Unknown job'; exit 2; }

for dir in "$root"/[0-9][0-9]_*; do
  job=$(basename "$dir")
  [[ -z "$selected" || "$job" == "$selected" ]] || continue
  dest="$output/$job"
  first=$dest
  [[ ! -f "$dir/rank_mapper.py" ]] || first="$output/${job}_stage1"
  echo "Hadoop $job stage 1"
  hadoop jar "$jar" "${opts[@]}" -D mapreduce.job.reduces=2 \
    -files "$dir/mapper.py,$dir/combiner.py,$dir/reducer.py" \
    -input "$input" -output "$first" -mapper 'python3 mapper.py' \
    -combiner 'python3 combiner.py' -reducer 'python3 reducer.py'
  if [[ -f "$dir/rank_mapper.py" ]]; then
    echo "Hadoop $job stage 2"
    hadoop jar "$jar" "${opts[@]}" -D mapreduce.job.reduces=1 \
      -files "$dir/rank_mapper.py,$dir/rank_reducer.py" \
      -input "$first/part-*" -output "$dest" \
      -mapper 'python3 rank_mapper.py' -reducer 'python3 rank_reducer.py'
  fi
done
