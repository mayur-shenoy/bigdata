videos = LOAD '$INPUT' USING PigStorage('\t') AS (video:chararray, views:long, likes:long, dislikes:long, comments:long, category:chararray, year:int);
result = FOREACH videos GENERATE video, dislikes AS metric;
ranked = ORDER result BY metric DESC, video ASC;
final = LIMIT ranked 20;
STORE final INTO '$OUTPUT' USING PigStorage('\t');
