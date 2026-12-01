videos = LOAD '$INPUT' USING PigStorage('\t') AS (video:chararray, views:long, likes:long, dislikes:long, comments:long, category:chararray, year:int);
g = GROUP videos BY year;
result = FOREACH g GENERATE group AS year, COUNT(videos) AS metric;
final = ORDER result BY year ASC;
STORE final INTO '$OUTPUT' USING PigStorage('\t');
