# Execution summary

The project processed the original YouTube dataset on 1 December 2026 with Ubuntu 24.04.4 LTS under
WSL2. Linux exposed 12 logical CPUs and 9.6 GiB RAM on the AMD Ryzen 5 5600H workstation. Runtime
artifacts, data, scratch space and outputs are in the project on D:.

| Component | Executed configuration |
| --- | --- |
| Python and Java | Python 3.12.3 and Eclipse Temurin 17.0.21.1 |
| Hadoop | Hadoop 3.5.0 Streaming JAR, LocalJobRunner, `file:///` |
| Hadoop tasks | Up to 3 concurrent local maps, 32 MiB input splits, 2 aggregation reducers, 1 ranking reducer |
| Pig | Pig 0.18.0 with `-x mapreduce`, LocalJobRunner, 2.5 GB Java heap |
| Spark | PySpark 3.5.3 with `local[8]`, a 4 GB driver and 32 shuffle partitions |
| Charts | Matplotlib 3.11.2, PNG at 300 DPI |

Java and Hadoop were copied from the existing lab runtime. Pig used the Maven binary with the shaded
RoaringBitmap and Commons Collections dependencies. HDFS and YARN were outside the local-mode experiment.
Recorded logs include the Hadoop job counters, Pig's compiled job DAGs, and Spark aggregate excerpts and RDD cross-check.

## Dataset and validation

- **Original**. 5,070,721 records, 310,463,718 bytes and 18 published partitions.
- **Cleaned**. 5,070,721 records and 209,049,298 bytes. Zero missing, duplicate or rejected rows.
- **Cleaned SHA-256**. `95ea2e008c8c3bbc6f1c9b4047884efaf8464c918d309a6f0cb557452202e747`
- **Checks**. 60 of 60 checks matched. The full suite includes all
  nine analyses, all category view totals and record counts from both category and year aggregates.
  The benchmark checks cover full category totals and top-ten order at every input size.

## Reproduction commands

```bash
source activate.sh
python data/download_reference.py
python preprocessing/clean_data.py data/raw/reference data/processed/youtube.tsv --delimiter tab --evidence
python benchmarks/run.py full_suite --framework hadoop
python benchmarks/run.py full_suite --framework pig
python benchmarks/run.py full_suite --framework spark
python benchmarks/run.py single_query
python tests/compare_outputs.py data/processed/youtube.tsv results --benchmark
python visualization/generate_charts.py results/spark results/charts --benchmarks results/benchmarks/performance.csv
python report/make_assets.py
```

The raw partitions were retrieved from the pinned GitHub revision and verified with the download script.
Engine and benchmark logs record the individual commands and their actual output.

## Completed performance experiment

Job 04 ran serially on the same nested prefixes and full dataset. Each fresh process wrote both
the complete category totals and the ordered top ten. The wall times include startup and writes. Spark
also reports session startup and application-phase timings. The full analytical run is recorded separately
in the CSV. The operating system's cache was warm from prior work and each framework/size has one trial.

| Input records | Hadoop Streaming (s) | Apache Pig (s) | PySpark (s) |
| ---: | ---: | ---: | ---: |
| 100,000 | 35.51 | 41.05 | 30.66 |
| 500,000 | 24.17 | 40.72 | 22.05 |
| 1,000,000 | 25.02 | 46.27 | 22.70 |
| 5,070,721 | 31.14 | 50.77 | 23.07 |

The archive contains analytical outputs, representative Hadoop intermediate data, charts, source snippets,
dataset previews, preprocessing audit, validation and readable terminal transcripts. The bulk raw and
cleaned datasets are available in the project workspace.
