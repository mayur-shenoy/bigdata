import argparse, os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def stage(source, target, mapper, reducer):
    # A UNIX sort is the local stand-in for Hadoop shuffle/sort.
    with tempfile.TemporaryDirectory() as td:
        mapped=Path(td)/'mapped'; ordered=Path(td)/'sorted'
        with source.open('rb') as inp, mapped.open('wb') as out:
            subprocess.run([sys.executable,str(mapper)],stdin=inp,stdout=out,check=True)
        with ordered.open('wb') as out:
            subprocess.run(['sort','-t','\t','-k1,1',str(mapped)],stdout=out,check=True,env={**os.environ,'LC_ALL':'C'})
        with ordered.open('rb') as inp, target.open('wb') as out:
            subprocess.run([sys.executable,str(reducer)],stdin=inp,stdout=out,check=True)

def run(source, output, selected=None):
    output.mkdir(parents=True,exist_ok=True)
    for job in sorted(ROOT.glob('[0-9][0-9]_*')):
        if selected and job.name != selected: continue
        target=output/(job.name+'.tsv')
        with tempfile.TemporaryDirectory() as td:
            intermediate=Path(td)/'stage1.tsv'
            stage(source, intermediate if (job/'rank_mapper.py').exists() else target, job/'mapper.py',job/'reducer.py')
            if (job/'rank_mapper.py').exists(): stage(intermediate,target,job/'rank_mapper.py',job/'rank_reducer.py')
        print(job.name, 'OK')

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('input',type=Path); p.add_argument('output',type=Path); p.add_argument('--job'); a=p.parse_args()
    if a.job and not (ROOT/a.job/'mapper.py').is_file(): p.error('unknown job')
    run(a.input,a.output,a.job)
