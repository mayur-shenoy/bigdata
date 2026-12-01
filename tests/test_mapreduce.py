"""Cross-check all nine outputs independently against Python reference calculations."""
import csv, collections, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class TestJobs(unittest.TestCase):
    def test_all_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d); clean=path/'clean.tsv'; out=path/'results'
            subprocess.run([sys.executable,str(ROOT/'preprocessing/clean_data.py'),str(ROOT/'data/sample/videos.csv'),str(clean)],check=True,capture_output=True)
            subprocess.run([sys.executable,str(ROOT/'hadoop/run_local.py'),str(clean),str(out)],check=True,capture_output=True)
            rows=[(v,int(w),int(l),int(dis),c,int(y)) for v,w,l,dis,_,c,y in csv.reader(clean.open(),delimiter='\t')]
            self.assertEqual(len(rows),120)
            def read(n): return [x.split('\t') for x in (out/(n+'.tsv')).read_text().splitlines()]
            for n,i in [('01_top_viewed',1),('02_top_liked',2),('03_top_disliked',3)]:
                expected=[[r[0],str(r[i])] for r in sorted(rows,key=lambda r:(-r[i],r[0]))[:20]]
                self.assertEqual(read(n),expected)
            views=collections.Counter(); likes=collections.Counter(); count=collections.Counter(); years=collections.Counter(); yc=collections.Counter()
            for v,w,l,d,c,y in rows:
                views[c]+=w; likes[c]+=l; count[c]+=1; years[y]+=1; yc[y,c]+=w
            self.assertEqual(read('04_category_views'),[[c,str(n)] for c,n in sorted(views.items(),key=lambda x:(-x[1],x[0]))[:10]])
            self.assertEqual(read('05_yearly_categories'),[[str(y),c,str(n)] for y in sorted(years) for (c,n) in [min(((c,n) for (yr,c),n in yc.items() if yr==y),key=lambda x:(-x[1],x[0]))]])
            self.assertEqual(read('06_category_count'),[[c,str(count[c])] for c in sorted(count)])
            self.assertEqual(read('07_average_views'),[[c,f'{views[c]/count[c]:.6f}'] for c in sorted(count)])
            self.assertEqual(read('08_engagement'),[[c,f'{likes[c]/views[c]:.6f}'] for c in sorted(count)])
            self.assertEqual(read('09_yearly_uploads'),[[str(y),str(years[y])] for y in sorted(years)])
    def test_combiner(self):
        for folder in sorted((ROOT/'hadoop').glob('[0-9][0-9]_*')):
            mapper=folder/'mapper.py'; combiner=folder/'combiner.py'; reducer=folder/'reducer.py'
            data=(ROOT/'data/processed/sample.tsv').read_bytes()
            mapped=subprocess.check_output([sys.executable,str(mapper)],input=data)
            sorted_data=b'\n'.join(sorted(mapped.splitlines()))+b'\n'
            combined=subprocess.check_output([sys.executable,str(combiner)],input=sorted_data)
            result1=subprocess.check_output([sys.executable,str(reducer)],input=sorted_data)
            result2=subprocess.check_output([sys.executable,str(reducer)],input=combined)
            self.assertEqual(result1,result2,folder.name)
if __name__=='__main__': unittest.main(verbosity=2)
