# Architecture

The original 18 GitHub TSV partitions pass through a Python schema check, ID deduplication and upload-year extraction. A single headerless TSV feeds three independent execution paths.

- Hadoop Streaming runs Python mappers, combiners and reducers through Hadoop’s local MapReduce framework. The ranking jobs run a second stage.
- Apache Pig compiles its Pig Latin scripts into MapReduce jobs. Both Pig and Hadoop use local storage in WSL2.
- PySpark uses DataFrames for all nine analyses and a separate RDD category-total calculation. The full analytical suite caches its input.

A Python reference pass over the cleaned rows validates the rankings, aggregate values and record counts. The verified Spark aggregates supply the analytical charts, while the benchmark charts use measured end-to-end times for a common workload at four input sizes.
