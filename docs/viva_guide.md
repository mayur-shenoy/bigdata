# Viva guide

## What was analysed?

The original GitHub repository publishes 18 YouTube metadata partitions. They held 5,070,721 records across 19 categories and publication years 2005–2017. All seven raw fields were present. The cleaner found no duplicates, rejected records or missing values. It retains the first valid observation of an ID if duplicates appear in future inputs.

The input contains historical cumulative engagement. The year comes from each video's publication timestamp. A 2014 category total therefore represents the snapshot views of videos published in 2014.

## Explain one job through all three engines

For category views, the Hadoop mapper emits `(category, views)`. Records sharing the same category reach the same reducer. A combiner can add values locally, reducing the number of pairs that cross the shuffle. The full-data counter for stage 1 shows 5,070,721 combiner input records and 127 combiner output records. The reducers emitted 19 category totals, and a second job sent those totals to one reducer for a global top 10.

Pig expresses the same steps with `LOAD`, `GROUP BY category`, `FOREACH … GENERATE SUM`, `ORDER`, `LIMIT` and `STORE`. Pig compiled the script to Hadoop MapReduce jobs with `-x mapreduce`.

PySpark groups the DataFrame by category and sums the views. It sorts the aggregate rows and returns the first ten. The RDD example maps rows to `(category, views)` pairs, filters, aggregates with `reduceByKey` and uses `takeOrdered`. The Python application compares the small RDD and DataFrame results for all 19 categories.

## Questions and answers

| Question | Answer |
| --- | --- |
| What is Hadoop Streaming? | Hadoop starts the Python programs and sends their inputs and outputs through stdin and stdout. |
| What did you use instead of a cluster? | Hadoop’s `LocalJobRunner` ran real MapReduce tasks on WSL2 with `file:///`. Pig used this runner for its generated MapReduce jobs. |
| How is the ranking global? | The second Hadoop job uses one reducer. It receives every candidate and retains a bounded top K. |
| How are ties handled? | Equal scores use ascending video ID or category. The validator checks both values and rank order. |
| What is the year/category key? | The first Hadoop job uses `year\|category`. The second ranks complete category totals separately within each year. Pig uses composite grouping and a nested sort. Spark uses a per-year window and `row_number`. |
| Why combine sums and counts? | Different partitions can contain different numbers of videos. Average views is the combined sum divided by the combined count. |
| How is engagement calculated? | Divide the sum of likes by the sum of views for the category. A zero view sum yields an undefined value. |
| What does the Spark cache do? | The full suite reuses the parsed DataFrame across nine analyses. The comparable benchmark starts a new process for each query. |
| What does `reduceByKey` demonstrate? | The RDD aggregates identical keys across partitions, with map-side combination of partial values. |
| How did you verify input and results? | SHA-256 verifies the downloads. The validator scans the cleaned TSV independently and checks all engine outputs and record counts. |
| What did the performance comparison measure? | End-to-end execution of job 04 at four shared input sizes, including process startup and output writes. Spark also logs session startup separately. |
| What was the leading category? | Music led total views with 117.10 billion and video count with 1,010,513. Shows led average views with about 367,972 per video. |
| Is the engagement winner representative? | Movies had the highest weighted ratio at 14.14% on only 16 videos. Treat the estimate in light of its small category size. |
| What happened in 2016 and 2017? | There was one record in each year. The later tail reflects the corpus coverage. |
| Can the timing results be generalized? | They are single-run measurements of this workload on one local WSL2 machine. Distributed clusters and different queries may behave differently. |

Use `report_assets/hadoop/job_counters.csv`, `report_assets/benchmarks/performance.csv` and `report_assets/findings.md` to demonstrate the actual run.
