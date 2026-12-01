# YouTube Big Data Lab presentation script

This is a five- to six-minute presentation. Start with the prototype PDF for its architecture diagram and code examples. Use the completed real-data charts for the results. [Report](Case_Study_Report.pdf) · [Findings](../report_assets/findings.md) · [Real-data charts](../results/charts)

## Mayur — Introduction and tech stack

*Show the title page and the tech stack on page 5.*

“Good morning, ma’am. Our case study is **YouTube Video Engagement and Popularity Analysis using Hadoop MapReduce, Apache Pig, and Apache Spark**.

“We wanted to answer three questions. Which videos and categories attracted the most views? How did engagement vary between categories? And what patterns could we see across publication years?

“We also wanted to see whether three different frameworks would give us the same answers when we used the same input and metric definitions. We used Python to clean and validate the data. Hadoop Streaming let us write the map and reduce steps explicitly. Pig Latin let us express the same analyses as a sequence of data operations. PySpark gave us DataFrames and RDDs for grouping, ranking, and aggregation. We ran the tools in Ubuntu through WSL2 and used Matplotlib for the charts.

“Now Chetan will walk you through how the data moves through the system.”

## Chetan — Architecture, dataset, and preprocessing

*Point to the diagram on page 6, then show the real raw and cleaned previews.*

“The pipeline starts with 18 historical data files. Each record contains a video ID, views, likes, dislikes, comments, category, and publication date. We checked the fields, validated the counts and dates, checked for duplicate video IDs, and extracted the publication year. All **5,070,721 records** passed these checks.

“We wrote the cleaned data into one tab-separated file. In the diagram, notice that the file branches out to Hadoop, Pig, and Spark. Each framework reads it independently. That gives us a common input for comparing their outputs.

“The metric definitions are shared too. Category engagement is total likes divided by total views for that category. When we group views by publication year, those are cumulative views for videos uploaded in that year.

“Aakash will now show how the three frameworks calculate the same result.”

## Aakash — Hadoop, Pig, and Spark implementation

*Use the category-view examples on pages 9–12.*

“Take one of our nine analyses, the top ten categories by total views. In Hadoop, the mapper emits a category and a view count for each video. The combiner adds partial totals locally. During shuffle and sort, records for the same category come together so the reducer can calculate its total. A second job ranks the completed totals to produce one global top ten.

“In Pig, we expressed that same work with LOAD, GROUP, SUM, ORDER, and LIMIT. Pig compiled the script into MapReduce jobs.

“In Spark, we grouped the DataFrame by category, summed the views, and sorted the totals. We cached the cleaned DataFrame because the full suite reused it across multiple queries. We also calculated category totals with the RDD operation reduceByKey and checked that they agreed with the DataFrame results.

“Amogh will now show what we found and how we verified it.”

## Amogh — Results, validation, benchmarks, and conclusion

*Show the real category-views and engagement charts, then the framework timing chart.*

“Music was the most viewed category in our dataset, with **117.1 billion views**, about **37 percent** of all recorded views. It also had the most videos, just over one million. Shows led average views per video at about **368,000**. Movies had the highest like-to-view ratio at **14.14 percent**, based on just **16 videos**, so that figure is sensitive to a few observations.

“We checked the outputs against a separate Python calculation. **All 60 checks matched**, covering rankings, category totals, year-wise results, engagement ratios, and the benchmark outputs.

“We also timed the same category-view query at four input sizes. On the full dataset, Hadoop took about **31 seconds**, Pig took **51 seconds**, and Spark took **23 seconds**. Those timings include startup and writing the results, and they describe this query on our laptop.

“All three frameworks produced consistent results on the same real dataset. The project let us compare how each framework expresses and executes the same analysis. Thank you. We’re happy to take questions.”
