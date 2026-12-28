import os
"""Run from TwinSprint with its virtual environment. Original portal files stay intact."""
import json
from pathlib import Path
import jwt, uvicorn
from dotenv import dotenv_values
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from app import app as portal, accounts, secret

root = Path(__file__).resolve().parent
app = FastAPI(title="StudentTwin360 • Day 28")
panel = """${student?'':'<section id="risk" style="border-top:4px solid #00766b">Loading historical predictions…</section>'}"""
script = r"""
<script>
const originalView = view;
view = async function(){
  await originalView();
  const box = document.getElementById('risk');
  if(!box)return;
  try {
    const r=await fetch('/risk/day28',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    const d=await r.json();
    if(!r.ok)throw Error(d.detail);
    const fmt=x=>x.toLocaleString('en-IN');
    const pct=(a,b)=>(100*a/b).toFixed(1)+'%';
    const modules=[...new Set(d.groups.map(g=>g.module))].sort();
    box.innerHTML='<small>OULAD · XGBOOST · HISTORICAL DATA</small><h2>Day 28 academic risk</h2>'+
      '<p>These enrolments are separate from the fictional accounts above. Flags are predictions for review.</p>'+
      '<label>Dataset <select id="riskSet"><option value="test">Test</option><option value="train">Training</option><option value="all">All</option></select></label> '+
      '<label>Module <select id="riskModule"><option value="">All modules</option></select></label>'+
      '<div id="riskStats" class="grid"></div><div id="riskBars"></div>'+
      '<small>Flagged when score exceeds '+d.cutoff+'. The flag rate measures how often the model raises an alert. It does not measure accuracy.</small>';
    for(const name of modules)el('riskModule').add(new Option(name,name));
    function draw(){
      const rows=d.groups.filter(g=>(val('riskSet')==='all'||g.split===val('riskSet'))&&(!val('riskModule')||g.module===val('riskModule')));
      const sum=(a,k)=>a.reduce((s,g)=>s+g[k],0);
      const n=sum(rows,'total'), f=sum(rows,'flagged');
      el('riskStats').innerHTML=n?[['Enrolments',fmt(n)],['Flagged',fmt(f)],['Unflagged',fmt(n-f)],['Flag rate',pct(f,n)]].map(([k,v])=>'<article>'+k+'<strong>'+v+'</strong></article>').join(''):'No matching records.';
      el('riskBars').innerHTML=modules.map(name=>{
        const subset=rows.filter(g=>g.module===name), total=sum(subset,'total'), flagged=sum(subset,'flagged');
        return total?'<p style="margin:14px 0"><b>'+esc(name)+'</b> · '+fmt(flagged)+' of '+fmt(total)+' flagged ('+pct(flagged,total)+')<progress value="'+flagged+'" max="'+total+'"></progress></p>':'';
      }).join('');
    }
    el('riskSet').onchange=el('riskModule').onchange=draw; draw();
  }catch(e){box.textContent='Risk dashboard unavailable. '+e.message}
}
</script>
"""

@app.get('/',response_class=HTMLResponse)
def homepage():
    lines=(root/'index.html').read_text(encoding='utf-8').splitlines()
    if not any('Historical data · Day 28' in line for line in lines):
        raise HTTPException(500,'Expected the original TwinSprint index.html')
    return HTMLResponse('\n'.join(panel if 'Historical data · Day 28' in line else line for line in lines)+script,
                        headers={'Cache-Control':'no-store'})

def read_groups():
    import psycopg
    env=dotenv_values(os.getenv('TWIN_ENV_PATH',root.parent/'.env'))
    cfg={name:env.get('DB_'+key) for name,key in zip(
        ['host','port','dbname','user','password'],['HOST','PORT','NAME','USER','PASSWORD'])}
    if not all(cfg.values()) or cfg['dbname']!='studenttwin360':
        raise HTTPException(503,'Check DB settings in StudentTwin360/.env.')
    with psycopg.connect(**cfg,connect_timeout=5) as db:
        db.read_only=True
        return db.execute("""
            SELECT split,code_module,count(*),count(*) FILTER (WHERE flagged),min(cutoff),max(cutoff)
            FROM public.student_risk_day28 GROUP BY split,code_module ORDER BY split,code_module
        """).fetchall()

@app.get('/risk/day28')
def risk(authorization:str=Header('')):
    try:
        claims=jwt.decode(authorization.removeprefix('Bearer '),secret,algorithms=['HS256'],
                          options={'require':['exp','sub']})
    except jwt.InvalidTokenError:
        raise HTTPException(401,'Sign in again.')
    if claims['sub'] not in ('faculty','admin'):
        raise HTTPException(403,'Staff access only.')
    try:
        import psycopg
    except ImportError:
        raise HTTPException(503,"Optional historical dataset is offline in this demo.")
    try:
        rows=read_groups()
    except psycopg.Error:
        raise HTTPException(503,'Check PostgreSQL, your .env and the student_risk_day28 table.') from None
    if not rows or len({x for row in rows for x in row[4:]})!=1:
        raise HTTPException(503,'Check imported records and cutoffs.')
    groups=[dict(split=s,module=m,total=n,flagged=f) for s,m,n,f,_,_ in rows]
    return JSONResponse(dict(groups=groups,cutoff=rows[0][4]),headers={'Cache-Control':'no-store'})

app.mount('/',portal)
if __name__=='__main__':
    print('Temporary accounts for this server only')
    for name,password in accounts.items():print(name,password)
    uvicorn.run(app,host='127.0.0.1',port=8766)
