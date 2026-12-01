videos = LOAD '$INPUT' USING PigStorage('\t') AS (video:chararray, views:long, likes:long, dislikes:long, comments:long, category:chararray, year:int);
g = GROUP videos BY (year, category);
 totals = FOREACH g GENERATE FLATTEN(group) AS (year, category), SUM(videos.views) AS metric;
 byyear = GROUP totals BY year;
 winners = FOREACH byyear { ranked = ORDER totals BY metric DESC, category ASC; winner = LIMIT ranked 1; GENERATE FLATTEN(winner); };
 final = ORDER winners BY year ASC;
STORE final INTO '$OUTPUT' USING PigStorage('\t');
