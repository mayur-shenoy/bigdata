#!/usr/bin/env bash
set -euo pipefail
# Usage: bash pig/run_all.sh INPUT OUTPUT [mapreduce|local] [JOB]
input=$1
output=${2%/}
mode=${3:-mapreduce}
selected=${4:-}
root=$(cd "$(dirname "$0")" && pwd -L)
if [[ "$mode" == local || "${YOUTUBE_LOCAL_FS:-1}" == 1 ]]; then
  input=$(realpath "$input")
  output=$(realpath -m "$output")
fi
if [[ -n ${YOUTUBE_RUN_ROOT:-} ]]; then
  pig_command=(bash "$root/pig.sh")
else
  pig_command=(pig)
fi
[[ -z "$selected" || -f "$root/$selected.pig" ]] || { echo 'Unknown job'; exit 2; }
for script in "$root"/[0-9][0-9]_*.pig; do
  name=$(basename "$script" .pig)
  [[ -z "$selected" || "$name" == "$selected" ]] || continue
  echo "Pig $name ($mode)"
  "${pig_command[@]}" -x "$mode" -param "INPUT=$input" -param "OUTPUT=$output/$name" "$script"
done
