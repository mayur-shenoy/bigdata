"""Run the nine YouTube analyses using PySpark DataFrames and an RDD cross-check."""
import argparse
from itertools import islice
from pathlib import Path
from time import perf_counter

from pyspark.sql import SparkSession, Window, functions as F

TOP_VIDEO_FIELDS = {
    '01_top_viewed': 'views',
    '02_top_liked': 'likes',
    '03_top_disliked': 'dislikes',
}
SCHEMA = 'video STRING, views LONG, likes LONG, dislikes LONG, comments LONG, category STRING, year INT'


def timing(name, start):
    print(f'TIMING\t{name}\t{perf_counter() - start:.3f}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input')
    parser.add_argument('output')
    parser.add_argument('--job', choices=['04_category_views'])
    args = parser.parse_args()

    start = perf_counter()
    spark = SparkSession.builder.appName('YouTubeBigDataAnalysis').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    timing('session_start', start)
    try:
        videos = (
            spark.read.schema(SCHEMA).option('sep', '\t')
            .option('quote', '').option('mode', 'FAILFAST').csv(args.input)
        )
        if not args.job:
            start = perf_counter()
            videos = videos.cache()
            print(f'Accepted videos: {videos.count():,}; input partitions: {videos.rdd.getNumPartitions()}', flush=True)
            timing('load_and_cache', start)

        def save(name, result):
            start = perf_counter()
            destination = f"{args.output.rstrip('/')}/{name}"
            result.coalesce(1).write.option('sep', '\t').option('quote', '').csv(destination)
            timing(name, start)
            print(f'{name} sample rows:', flush=True)
            for part in sorted(Path(destination).glob('part-*')):
                with part.open(encoding='utf-8') as source:
                    for line in islice(source, 10):
                        print(line.rstrip('\n'), flush=True)

        categories = videos.groupBy('category').agg(
            F.sum('views').alias('views_total'),
            F.sum('likes').alias('likes_total'),
            F.count('*').alias('videos'),
        )
        if not args.job:
            for name, field in TOP_VIDEO_FIELDS.items():
                save(name, videos.select('video', F.col(field).alias('metric')).orderBy(F.desc('metric'), 'video').limit(20))
        categories = categories.cache()

        category_views = categories.select('category', F.col('views_total').alias('metric'))
        save('04_category_views', category_views.orderBy(F.desc('metric'), 'category').limit(10))
        save('04_category_views_stage1', category_views.orderBy('category'))
        if args.job:
            return

        yearly = videos.groupBy('year', 'category').agg(F.sum('views').alias('metric'))
        window = Window.partitionBy('year').orderBy(F.desc('metric'), 'category')
        winners = yearly.withColumn('rank', F.row_number().over(window)).filter(F.col('rank') == 1)
        save('05_yearly_categories', winners.drop('rank').orderBy('year'))
        save('06_category_count', categories.select('category', F.col('videos').alias('metric')).orderBy('category'))
        save('07_average_views', categories.select('category', (F.col('views_total') / F.col('videos')).alias('metric')).orderBy('category'))
        save('08_engagement', categories.select('category', F.when(F.col('views_total') > 0,
                                                                  F.col('likes_total') / F.col('views_total')).alias('metric')).orderBy('category'))
        save('09_yearly_uploads', videos.groupBy('year').count().orderBy('year'))

        start = perf_counter()
        rdd_totals = (
            videos.select('category', 'views').rdd.map(lambda row: (row.category, row.views))
            .filter(lambda pair: pair[0] is not None)
            .reduceByKey(lambda left, right: left + right)
        )
        # Each action returns at most one row per category.
        dataframe_totals = {row.category: row.metric for row in category_views.collect()}
        rdd_ranked = rdd_totals.takeOrdered(len(dataframe_totals), key=lambda pair: (-pair[1], pair[0]))
        if dict(rdd_ranked) != dataframe_totals:
            raise RuntimeError('RDD and DataFrame category totals disagree')
        print('RDD category totals:', rdd_ranked, flush=True)
        timing('rdd_category_totals', start)
        categories.unpersist()
        videos.unpersist()
    finally:
        spark.stop()


if __name__ == '__main__':
    main()
