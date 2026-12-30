"""上線前的壓力測試：輪流把每個來源拿掉最新一期，確認所有頁面都算得出來。python check.py，約 5 分鐘。
只有一期的 listrev，以及人工讀取的 housetw，失敗是正常的。"""
import os,re,csv,sys,shutil,subprocess,time,glob
from concurrent.futures import ThreadPoolExecutor
G=os.path.dirname(os.path.abspath(__file__));MOD="build cpinow growth ridge labor gdp finance cycle outlook policy price jobs credit housing daily rates early native mix revenue food world mood atlas twmd overview".split()
src={m:open(f'{G}/{m}.py').read() for m in MOD}
csvs=[os.path.basename(f)[:-4] for f in glob.glob(G+'/db/*.csv')]
def uses(m,k):return re.search(r'(?<![A-Za-z_])'+k+r'(?![A-Za-z_])',src[m])
jobs=[]
for k in csvs:
    if k in('forecasts','shadow','nowcast','cpinow','cpi_items'):continue
    ms=[m for m in MOD if uses(m,k)]
    if ms:jobs.append((k,ms))
def one(j):
    k,ms=j;d=f'/tmp/st/{k}';shutil.rmtree(d,ignore_errors=True);os.makedirs(d)
    for f in glob.glob(G+'/*.py'):shutil.copy(f,d)
    shutil.copytree(G+'/db',d+'/db');shutil.copytree(G+'/data',d+'/data')
    for x in('raw','manual','shadow'):
        if os.path.exists(f'{G}/{x}'):os.symlink(f'{G}/{x}',f'{d}/{x}')
    p=f'{d}/db/{k}.csv';R=list(csv.reader(open(p)));mx={}
    ps=sorted({r[1] for r in R[1:]});
    last=ps[-1]
    if re.fullmatch(r'\d{4}-\d\d-\d\d',last):drop={q for q in ps if q[:7]==last[:7]} if len({q[:7] for q in ps})>1 else set()
    else:drop={last}
    csv.writer(open(p,'w',newline='')).writerows([r for r in R if r[1] not in drop]);out=[]
    for m in ms:
        r=subprocess.run([sys.executable,m+'.py'],cwd=d,capture_output=True,text=True,stdin=subprocess.DEVNULL,env={**os.environ,'OPENBLAS_NUM_THREADS':'1'})
        if r.returncode:out.append((m,r.stderr.strip().split('\n')[-1][:140],[l.strip()[:150] for l in r.stderr.split('\n') if 'line ' in l][-1]))
    shutil.rmtree(d,ignore_errors=True)
    print(k,sorted(drop)[-1:] ,len(ms),out or 'ok',flush=True)
t=time.time()
with ThreadPoolExecutor(3) as ex:list(ex.map(one,jobs))
print('done',round(time.time()-t))
