"""Run alongside the original TwinSprint files. Fictional DBMS demo only."""
import re
from contextlib import closing
import jwt
import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from app import accounts, connect, secret
import risk_portal
from evaluate_json import evaluate, LIMITS

app = FastAPI(title="StudentTwin360 faculty review")
button = """<div style="margin:1em 0">
<button type="button" onclick="reviewKey(this,${y.id})">Review with Gemini</button>
<small>DBMS primary key only · Sends fictional answer text to Gemini</small>
<pre style="white-space:pre-wrap" aria-live="polite"></pre></div>"""
js = """
<script>
async function reviewKey(btn,id){
 const out=btn.parentElement.querySelector('pre');
 if(!confirm('Use the 10-mark primary key rubric? Only send fictional answers without personal details.'))return;
 btn.disabled=true;
 out.textContent='Checking answer…';
 try{
  const r=await fetch('/faculty/primary-key/'+id,{method:'POST',headers:{Authorization:'Bearer '+token}});
  const d=await r.json();
  if(!r.ok)throw Error(d.detail||'Review unavailable');
  const field=document.getElementById('g'+id);
  if(!field||!btn.isConnected)return;
  out.textContent=['Gemini suggests '+d.suggested_marks+'/10 · Pending faculty review',
   ...Object.entries(d.limits).map(([k,v])=>k+' '+d[k]+'/'+v+' — '+d[k+'_reason']),
   'Feedback: '+d.feedback,'Enter your chosen mark below before approving.'].join('\\n');
 }catch(e){out.textContent=e.message}
 finally{btn.disabled=false}
}
</script>
"""

@app.get("/")
def home():
    page = risk_portal.homepage().body.decode()
    marker = "Keyword estimate · Check accuracy manually"
    if marker not in page:
        raise HTTPException(500, "Expected the original TwinSprint review form.")
    return HTMLResponse(page.replace(marker, button + marker) + js,
                        headers={"Cache-Control":"no-store"})


@app.post("/faculty/primary-key/{answer_id}")
def suggest(answer_id: int, authorization: str = Header("")):
    try:
        claims = jwt.decode(authorization.removeprefix("Bearer "), secret,
                            algorithms=["HS256"], options={"require":["sub","exp"]})
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again.") from None
    if claims["sub"] != "faculty":
        raise HTTPException(403, "Faculty only.")
    with closing(connect()) as db:
        row = db.execute("""SELECT a.body,a.grade,t.course,t.title FROM answers a
                            JOIN tasks t ON a.task=t.id WHERE a.id=?""",(answer_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Submission missing.")
    if row["grade"] is not None:
        raise HTTPException(409, "Already approved.")
    if row["course"] != "DBMS" or not re.search(r"\bprimary\s+key\b",row["title"],re.I):
        raise HTTPException(422, "Only the DBMS primary key exercise is supported.")
    if not 0 < len(row["body"].strip()) <= 5000:
        raise HTTPException(422, "Use 1 to 5000 characters.")
    try:
        report = evaluate(row["body"])
    except SystemExit:
        raise HTTPException(503, "Check GEMINI_API_KEY and retry.") from None
    except Exception:
        raise HTTPException(502, "Gemini review unavailable. Review manually or retry.") from None
    return JSONResponse(dict(report, limits=LIMITS), headers={"Cache-Control":"no-store"})


app.mount("/", risk_portal.app)
if __name__ == "__main__":
    print("Temporary logins for port 8767")
    for name, password in accounts.items():
        print(name, password)
    uvicorn.run(app, host="127.0.0.1", port=8767)
