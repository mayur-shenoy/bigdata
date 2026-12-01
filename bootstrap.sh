#!/usr/bin/env bash
# Install a portable x86-64 Linux runtime under the project directory.
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p .runtime/{downloads,tmp,pig/lib}
source activate.sh
download() {
  curl -fsSL --retry 3 "$1" -o "$2.partial" || return
  mv -- "$2.partial" "$2"
}

if [[ ! -x .runtime/java/bin/java ]]; then
  java_name=OpenJDK17U-jre_x64_linux_hotspot_17.0.21.1_2.tar.gz
  java_archive=".runtime/downloads/$java_name"
  download "https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.21.1%2B2/$java_name" "$java_archive"
  printf '%s  %s\n' 5a092a0bc21de4c3d855480edd7945be9cfe157b38cdb84dac280511893bb009 "$java_archive" | sha256sum -c -
  mkdir -p .runtime/java
  tar -xzf "$java_archive" --strip-components=1 -C .runtime/java
fi

if [[ ! -x .runtime/hadoop-3.5.0/bin/hadoop ]]; then
  hadoop_archive=.runtime/downloads/hadoop-3.5.0.tar.gz
  hadoop_name=hadoop-3.5.0/hadoop-3.5.0.tar.gz
  download "https://downloads.apache.org/hadoop/common/$hadoop_name" "$hadoop_archive" ||
    download "https://archive.apache.org/dist/hadoop/common/$hadoop_name" "$hadoop_archive"
  printf '%s  %s\n' 04ab94496cc00c8b7a28d03f6308eff8d2a4e7f37a9da5e8e086e4d6fc990e7a94d661908f6a6136039536efb362614b8aecdef185b5fb8ed588f0b152c7aa16 "$hadoop_archive" | sha512sum -c -
  tar -xzf "$hadoop_archive" -C .runtime
fi

if [[ ! -x .venv/bin/python ]]; then python3 -m venv --without-pip .venv; fi
if ! .venv/bin/python -m pip --version > /dev/null 2>&1; then
  download https://bootstrap.pypa.io/get-pip.py .runtime/downloads/get-pip.py
  .venv/bin/python .runtime/downloads/get-pip.py
fi
.venv/bin/python -m pip --disable-pip-version-check install -r requirements.txt

central=https://repo.maven.apache.org/maven2
while IFS= read -r artifact; do
  dest=".runtime/pig/lib/${artifact##*/}"
  if [[ ! -s "$dest" ]]; then download "$central/$artifact" "$dest"; fi
done < config/pig-dependencies.txt

if [[ ! -s .runtime/pig/lib/RoaringBitmap-shaded-0.7.14.jar ]]; then
  maven_version=3.9.11
  if [[ ! -x ".runtime/apache-maven-$maven_version/bin/mvn" ]]; then
    archive="apache-maven-$maven_version-bin.tar.gz"
    url="$central/org/apache/maven/apache-maven/$maven_version/$archive"
    download "$url" ".runtime/downloads/$archive"
    checksum=$(curl -fsSL "$url.sha512" | awk '{print $1}')
    printf '%s  %s\n' "$checksum" ".runtime/downloads/$archive" | sha512sum -c -
    tar -xzf ".runtime/downloads/$archive" -C .runtime
  fi
  mkdir -p .runtime/pig-shade
  cp config/pig-roaringbitmap.pom.xml .runtime/pig-shade/pom.xml
  bash ".runtime/apache-maven-$maven_version/bin/mvn" -B -f .runtime/pig-shade/pom.xml \
    -Dmaven.repo.local="$YOUTUBE_RUN_ROOT/.runtime/maven-repository" package
  cp .runtime/pig-shade/target/RoaringBitmap-shaded-0.7.14.jar .runtime/pig/lib/
fi

java -version
hadoop version
bash pig/pig.sh -version
spark-submit --version
