videos = LOAD '$INPUT' USING PigStorage('\t') AS (video:chararray, views:long, likes:long, dislikes:long, comments:long, category:chararray, year:int);
g = GROUP videos BY category;
result = FOREACH g GENERATE group AS category, AVG(videos.views) AS metric;
final = ORDER result BY category ASC;
STORE final INTO '$OUTPUT' USING PigStorage('\t');
