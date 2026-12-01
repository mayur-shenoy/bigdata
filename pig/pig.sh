#!/usr/bin/env bash
# Apache Pig's Maven binary, with this project's Hadoop client and Pig dependencies.
set -euo pipefail
: "${YOUTUBE_RUN_ROOT:?Source activate.sh first}"
classpath=$("$HADOOP_HOME/bin/hadoop" classpath --glob)
exec "$JAVA_HOME/bin/java" -Xmx2500m "-Djava.io.tmpdir=$TMPDIR" \
  -cp "$classpath:$YOUTUBE_RUN_ROOT/.runtime/pig/lib/*" org.apache.pig.Main "$@"
