# YouTube Video Engagement and Popularity Analysis

Hadoop Streaming, Apache Pig and PySpark each completed nine analyses on **5,070,721 real videos**. An independent reference calculation checks each engine’s results against the same cleaned input.

## Download the completed case study

The source, finished analytical outputs, charts, validation results, and team presentation script are
in this repository. The [case study release](https://github.com/mayur-shenoy/bigdata/releases/tag/case-study-v1)
includes the bulk files. Extract the ZIP files at the project root to restore these paths.

| Release asset | Contents |
| --- | --- |
| youtube-raw.zip | All 18 pinned original partitions under data/raw/reference/ |
| youtube-cleaned.zip | The 5,070,721-record data/processed/youtube.tsv |
| benchmark-and-hadoop-intermediates.zip | The three benchmark inputs and the six large first-stage Hadoop outputs |
| report_assets.zip | Report-ready figures, logs, results, findings, and code excerpts |
| SHA256SUMS.txt | SHA-256 checksums for the download archives |

The portable setup below recreates the local Java, Hadoop, Pig, and Python runtime from its dependencies.
Read the [presentation script](docs/presentation_script.md) and [execution summary](report_assets/execution_summary.md)
for the results and demonstration sequence.

## Dataset

The 18 original partitions are ordinary files in the reference repository at revision `bbde0d1a075082186c7e9de8a76aad6b5638aafc` (18 October 2017). They download directly from GitHub with no Git LFS, account or API key. The authors obtained video IDs from YouTube-8M and queried the YouTube API. They report collecting roughly 603 MB. The 18 published parts total **310,463,718 bytes**. The repository provides no exact collection dates. [Reference methodology](https://github.com/ishmeetkohli/youtubeDataAnalysis) · [Pinned data directory](https://github.com/ishmeetkohli/youtubeDataAnalysis/tree/bbde0d1a075082186c7e9de8a76aad6b5638aafc/data)

| Measure | Observed value |
| --- | ---: |
| Raw files | 18 |
| Raw and accepted rows | 5,070,721 each |
| Missing values, rejected rows and duplicate video IDs | 0 each |
| Cleaned TSV size | 209,049,298 bytes |
| Publication years | 2005–2017 |
| Categories | 19 |

Raw columns are `video_id, views, likes, dislikes, comments, category, published_date`. The cleaner validates field counts, numeric ranges and ISO timestamps. It collapses category whitespace and extracts the publication year. For repeated IDs it retains the first valid row in partition and row order so that each video contributes one set of cumulative counts. The SHA-256 manifest verifies each original part.

## Environment

Use x86-64 WSL2 Ubuntu, Bash, Python 3.12 with venv support, curl and tar. The project runtime uses Java 17.0.21.1, Hadoop 3.5.0, Pig 0.18.0, PySpark 3.5.3 and Matplotlib 3.11.2. Java and Hadoop were copied from the existing lab runtime. Pig and the Python packages are also project-local. Compilation and installation require no administrator privileges or restart. [Hadoop](https://hadoop.apache.org/releases.html) · [Pig](https://pig.apache.org/releases.html) · [Spark](https://spark.apache.org/docs/3.5.3/)

The runtimes, caches, scratch space and results live under the project on D:. Activation creates a short WSL symlink in `/tmp` for Java launchers and Hadoop's distributed cache. It sets `JAVA_HOME`, `HADOOP_HOME`, `HADOOP_CONF_DIR`, `SPARK_HOME`, `PYSPARK_PYTHON` and the project temp directory.

Hadoop Streaming runs through `LocalJobRunner` with `file:///`. Pig uses `-x mapreduce` and compiles Pig Latin to jobs on the same local Hadoop runner. HDFS and YARN services are optional. Spark uses `local[8]`, a 4 GB driver and 32 shuffle partitions because WSL exposed 9.6 GiB RAM. The project uses CPU processing.

## Quick demo

From the project folder, run the same command in PowerShell or Ubuntu:

    python run_demo.py

The runner uses WSL2 Ubuntu and compares job 04 across Hadoop Streaming, Pig MapReduce, and
PySpark on 100,000 real videos. It prints the verified top ten and saves the three logs and
a JSON summary to a fresh folder under results/demo/. Each run takes about two minutes on
the original workstation. Use python3 in Ubuntu if python is unavailable.

On a fresh clone, run bash bootstrap.sh in Ubuntu once and extract the cleaned-dataset or
benchmark-input archive from the release. The runner uses the saved 100,000-row subset when
present. With only the full cleaned TSV, it prepares the same prefix for the demo.


## Run in Ubuntu

```bash
cd '/mnt/d/All projects/bs case study/YouTube_Hadoop_Pig_Spark_Project/youtube_big_data'
bash bootstrap.sh
source activate.sh
mkdir -p results/logs
python data/download_reference.py | tee results/logs/download-verification.log
python preprocessing/clean_data.py data/raw/reference data/processed/youtube.tsv --delimiter tab --evidence
python benchmarks/run.py full_suite
python benchmarks/run.py single_query
python tests/compare_outputs.py data/processed/youtube.tsv results --benchmark | tee results/logs/validation.log
python visualization/generate_charts.py results/spark results/charts --benchmarks results/benchmarks/performance.csv
python report/make_assets.py
```

The installer reuses installed files. The benchmark runner resumes completed measurements from `results/benchmarks/runs/`. For independent tests with fresh output paths:

```bash
bash hadoop/run_hadoop.sh data/processed/youtube.tsv results/hadoop_demo local 04_category_views
bash pig/run_all.sh data/processed/youtube.tsv results/pig_demo mapreduce 04_category_views
spark-submit --master 'local[8]' --driver-memory 4g --conf spark.sql.shuffle.partitions=32 \
  --conf "spark.local.dir=$TMPDIR/spark" spark/analysis.py data/processed/youtube.tsv results/spark_demo
python -m unittest discover -s tests -p test_mapreduce.py
```

The unit tests use the 120-video fixture to check the mapper/reducer logic and combiners. All analytical deliverables, charts and performance runs use the real input.

## Analyses

| Job | Metric | Hadoop example |
| --- | --- | --- |
| 01–03 | Global top 20 by views, likes and historical dislikes | Aggregate by video ID and run one global ranking reducer |
| 04 | Top 10 categories by total views | Sum by category, keep all category totals and rank globally |
| 05 | Leading category by total views within each publication year | Sum by year and category, then rank per year |
| 06 | Video count by category | Sum mapper-emitted ones |
| 07 | Average views per video by category | Merge view sums and counts, then divide |
| 08 | Weighted like-to-view ratio by category | Divide total likes by total views. A zero denominator yields an undefined value |
| 09 | Upload counts by publication year | Sum ones for each publication year |

Pig uses `LOAD`, `FILTER`, `FOREACH … GENERATE`, `GROUP`, `SUM`, `AVG`, `COUNT`, `ORDER`, `LIMIT` and `STORE`. Spark uses typed DataFrames, grouping, sorting, a window with `row_number` and a cache for the full suite. A separate partitioned RDD example uses `map`, `filter`, `reduceByKey` and `takeOrdered` to verify category totals.

Rankings sort by descending score and ascending ID or category. Validation checks rank order, category counts and totals, annual results, exact integers and fractional outputs within the Hadoop precision. A publication-year comparison groups cumulative views by upload cohort.

## Outputs and benchmarks

| Path | Contents |
| --- | --- |
| `data/raw/reference/` | Original source parts |
| `data/processed/` | Common TSV, audit, previews and three nested benchmark inputs |
| `hadoop/`, `pig/`, `spark/` | Engine implementations |
| `results/hadoop/`, `results/pig/`, `results/spark/` | Actual framework `part-*` outputs |
| `results/logs/` | Environment and execution transcripts |
| `results/validation/` | Independent checks and summary |
| `results/benchmarks/` | Timings, logs and benchmark outputs |
| `results/charts/` | Eleven 300 DPI charts |
| `report_assets/` and `report_assets.zip` | Findings, execution summary, outputs, logs, charts and code examples |

The comparable benchmark runs job 04 serially on identical 100,000-, 500,000- and 1,000,000-record prefixes and the full corpus. Each measurement includes a fresh application startup, aggregation, ranking and output writes. Spark also records session initialization and application-phase timings. Full-suite measurements are reported separately because Spark shares a cache across the nine queries. Each scalability data point is a single measurement on this workstation.

## Troubleshooting

- **Runtime missing**. Run `bash bootstrap.sh` and `source activate.sh` in Ubuntu. Check `java -version`, `hadoop version`, `bash pig/pig.sh -version` and `spark-submit --version`.
- **Pig class missing**. Check `.runtime/pig/lib/` against `config/pig-dependencies.txt`. The portable Pig setup also uses the shaded RoaringBitmap JAR built by the bootstrap script.
- **An output directory already exists**. Use a new manual output path. For a failed timed run, move that job’s partial output directories out of the intended location and retry.
- **Memory or disk constraints**. Check `free -h` and `df -h /mnt/d` in Ubuntu. Hadoop's top-video jobs write large intermediates. Use fewer Spark threads or a smaller driver heap if the available WSL memory changes.
- **External HDFS cluster**. Set its `HADOOP_CONF_DIR`, upload the input with `hdfs dfs -put` and use the Hadoop runner's `hdfs` mode and `YOUTUBE_LOCAL_FS=0 bash pig/run_all.sh INPUT OUTPUT mapreduce`.

The [viva guide](docs/viva_guide.md) explains the implementation. The original report PDF records the synthetic prototype. The report assets supply real-data evidence for updating it.
