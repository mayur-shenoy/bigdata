# Findings

The corpus contains 5,070,721 distinct videos across 19 categories and publication
years 2005–2017. All 60 checks matched, including the benchmark outputs.

## Video rankings

- `nfWlot6h_JM` led the ranking by views with 2,219,129,360.
- `nfWlot6h_JM` led the ranking by likes with 6,259,021.
- `nfWlot6h_JM` led the ranking by historical dislikes with 740,783.

## Categories

- **Total views**. Music led with 117,101,102,364 of the corpus’s 314,015,729,315 views
  (37.3%). Entertainment was second with 48,061,098,051.
- **Video count**. Music led with 1,010,513 videos,
  or 19.9% of the corpus.
- **Average views**. Shows led with 367,972 views per video across 16,417 videos.
- **Weighted engagement**. Movies led with 14.14% on 16 videos.
  Among categories with at least 100,000 videos, Gaming led at 1.22% on
  559,520 videos. The small Movies category can be sensitive to a few observations.

## Publication years

- **Category popularity**. Music led 11 of 13 annual cohorts. Its largest annual cohort
  by cumulative views was 2014 at 19,450,177,472 views.
- **Upload distribution**. The largest cohort was 2013 with 806,701 videos. Only 1
  video appears in 2016 and 1 in 2017. This sparse tail limits year-to-year comparisons.

The original corpus was sampled through YouTube-8M IDs and the YouTube API. The source gives no exact
collection dates. The annual view figures are cumulative counts for videos published in each year.
[Original dataset methodology](https://github.com/ishmeetkohli/youtubeDataAnalysis)

## Performance and scalability

| Input records | Hadoop Streaming (s) | Apache Pig (s) | PySpark (s) |
| ---: | ---: | ---: | ---: |
| 100,000 | 35.51 | 41.05 | 30.66 |
| 500,000 | 24.17 | 40.72 | 22.05 |
| 1,000,000 | 25.02 | 46.27 | 22.70 |
| 5,070,721 | 31.14 | 50.77 | 23.07 |

PySpark had the shortest observed time at all four measured sizes. Each value is one end-to-end measurement of the category-total and top-ten workload on this
WSL2 machine. Process startup and result writes are included.
