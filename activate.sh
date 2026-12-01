# Source from Bash in WSL2 or Linux.
export YOUTUBE_PROJECT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# Java launchers and Hadoop's distributed cache expect paths without spaces.
youtube_alias="/tmp/youtube-lab-$UID-$(printf '%s' "$YOUTUBE_PROJECT" | sha256sum | cut -c1-12)"
ln -sfnT -- "$YOUTUBE_PROJECT" "$youtube_alias" || return
export YOUTUBE_RUN_ROOT="$youtube_alias"
export JAVA_HOME="$youtube_alias/.runtime/java"
export HADOOP_HOME="$youtube_alias/.runtime/hadoop-3.5.0"
export HADOOP_CONF_DIR="$youtube_alias/config/hadoop"
export SPARK_HOME="$youtube_alias/.venv/lib/$(python3 -c 'import sys; print(f"python{sys.version_info.major}.{sys.version_info.minor}")')/site-packages/pyspark"
export PYSPARK_PYTHON="$youtube_alias/.venv/bin/python"
export SPARK_LOCAL_IP=127.0.0.1
export TMPDIR="$youtube_alias/.runtime/tmp"
export PIP_CACHE_DIR="$youtube_alias/.runtime/pip-cache"
export MPLCONFIGDIR="$youtube_alias/.runtime/matplotlib"
export PATH="$youtube_alias/.venv/bin:$JAVA_HOME/bin:$HADOOP_HOME/bin:$SPARK_HOME/bin:$PATH"
mkdir -p "$TMPDIR" "$MPLCONFIGDIR"
unset youtube_alias
