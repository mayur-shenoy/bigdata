videos = LOAD '$INPUT' USING PigStorage('\t') AS (video:chararray, views:long, likes:long, dislikes:long, comments:long, category:chararray, year:int);
g = GROUP videos BY category;
result = FOREACH g GENERATE group AS category, SUM(videos.views) AS metric;
STORE result INTO '${OUTPUT}_stage1' USING PigStorage('\t');
ranked = ORDER result BY metric DESC, category ASC;
final = LIMIT ranked 10;
STORE final INTO '$OUTPUT' USING PigStorage('\t');
