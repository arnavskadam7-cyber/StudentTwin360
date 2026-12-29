let recordsTimer360
function records360(){
 return '<h1>Exams and meeting attendance</h1>'+ (faculty?`<form class="panel stack" id="examForm360"><h2>Record exam marks</h2>
 <label>Student and course<select name="pair">${data.roster.map((r,i)=>'<option value="'+i+'">'+esc(r.student_id+' · '+r.course)+'</option>').join('')}</select></label>
 <label>Exam name and term<input required maxlength="100" name="exam" placeholder="Semester 7 Midterm 1"></label>
 <div class="row"><label>Marks<input name="marks" required type="number" step="any" min="0"></label>
 <label>Out of<input name="maximum" required type="number" step="any" min="0.01" max="10000" value="100"></label></div>
 <button class="primary">Save result</button><small>Using the same exam name for this student and course updates the existing result.</small></form>`:'')+
 '<section class="panel stack" id="records360body">Loading…</section>'
}
async function loadRecords360(){
 clearTimeout(recordsTimer360)
 const box=$('records360body'),form=$('examForm360')
 if(form)form.onsubmit=async e=>{
   e.preventDefault()
   const d=Object.fromEntries(new FormData(form)),r=data.roster[d.pair]
   if(!r)return toast('Select an enrolment')
   await api('/twin/exams',{student:r.student_id,course:r.course,marks:+d.marks,maximum:+d.maximum,exam:d.exam})
   toast('Exam result saved');loadRecords360()
 }
 async function read(){
  if(!box.isConnected)return
  try{
   const d=await api('/twin/records')
   const date=t=>new Date(t*1000).toLocaleString()
   function grid(head,rows){
    return rows.length?'<div style="overflow:auto"><table><thead><tr>'+head.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td style="padding:8px">'+esc(String(x))+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<small>No entries yet.</small>'
   }
   box.innerHTML='<h2>Exam marks</h2>'+grid(['Student','Course','Exam','Marks','Updated'],d.exams.map(r=>[r.student,r.course,r.exam,r.marks+' / '+r.maximum,date(r.updated)]))+
   '<h2>Classroom visits</h2><small>Each rejoin starts another visit. Duration measures connection time. The course attendance percentage is separate.</small>'+
   grid(['Student','Class','Joined','Left','Seconds','Status'],d.visits.map(r=>[r.student,r.course+' · '+r.title,date(r.joined_at),r.left_at?date(r.left_at):'—',(r.left_at||r.last_seen)-r.joined_at,r.reason||'Connected']))
  }catch(e){box.textContent=e.message}
  if(box.isConnected){clearTimeout(recordsTimer360);recordsTimer360=setTimeout(read,10000)}
 }
 await read()
}
function upload360(id,el){
 const recording=crypto.randomUUID().replaceAll('-','')
 let pending=Promise.resolve(),count=0,failure=null
 const msg=el.querySelector('.status')
 function push(blob){
  for(let start=0;start<blob.size;start+=4500000){
   const segment=blob.slice(start,start+4500000),n=count++
   pending=pending.then(async()=>{
    if(failure)return
    for(let i=0;i<3;i++){
     try{
      const r=await fetch('/twin/part/'+id+'/'+recording+'/'+n+'?consent=true',{method:'POST',headers:{Authorization:'Bearer '+token},body:segment})
      if(!r.ok)throw Error('Upload failed. Check storage and sign in again if needed.')
      msg.textContent='Saved '+(n+1)+' recording segments'
      return
     }catch(e){if(i===2)failure=e;else await new Promise(res=>setTimeout(res,1500))}
    }
   })
  }
 }
 async function finish(){
  await pending
  if(failure)throw failure
  await api('/twin/seal/'+id,{recording,count})
  if(el.querySelector('.autoSpeech')?.checked){
   msg.textContent='Recording saved. Preparing a private transcript…'
   try{await api('/twin/transcript/'+id+'?consent=true',{})}catch(e){toast('Recording saved. '+e.message)}
  }
 }
 return {push,finish}
}

async function rememberAnswer360(question,answer){
 if(!$('remember360')?.checked||!answer)return
 try{await api('/twin/history',{question,answer});if($('saved360')?.parentNode.open)await readHistory360()}
 catch(e){toast('Cloud history could not be updated.')}
}
async function readHistory360(){
 const box=$('saved360'),rows=await api('/twin/history')
 box.textContent=rows.length?'':'No saved answers.'
 for(const r of rows){
  const title=document.createElement('strong'),a=document.createElement('p')
  title.textContent=new Date(r.saved_at*1000).toLocaleString()+' · '+r.question
  a.style.whiteSpace='pre-wrap';a.textContent=r.answer
  box.append(title,a)
 }
}
async function clearHistory360(){
 if(!confirm('Delete all saved study answers for this account?'))return
 await api('/twin/history/clear',{})
 await readHistory360()
}
