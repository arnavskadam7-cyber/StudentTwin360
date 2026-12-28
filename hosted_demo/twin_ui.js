let profile360
const fields360=f=>Object.fromEntries(new FormData(f))
const select360=(list,selected)=>list.map(x=>`<option ${x===selected?'selected':''}>${esc(x)}</option>`).join('')
const localday360=()=>new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10)
function account360(){
 const profiles=profile360.profiles||[]
 return `<h1>${admin?'Accounts':'Profile'}</h1><section class="panel stack"><h2>${esc(profile360.name)}</h2><small>ID ${esc(data.user)} · ${profile360.semester?'Semester '+profile360.semester:'Local portal'}</small>
 <form class="stack" onsubmit="password360(event)"><h3>${admin?'Activate an account or reset a password':'Change password'}</h3>
 ${admin?`<label>Account<select name="user">${select360(['faculty',...profiles.map(p=>p.uid),'admin'])}</select></label>`:''}
 <label>New password · at least 12 characters<input name="password" type="password" autocomplete="new-password" minlength="12" maxlength="128" required></label>
 <label>Confirm password<input name="confirm" type="password" autocomplete="new-password" required></label>
 <button class="primary">Save password</button></form></section>
 ${admin?`<section class="panel stack"><h2>Register a student or update enrolment</h2><p>Use a fictional numeric ID. Reusing an ID updates the profile and selected course. A new account needs a password above.</p>
 <form class="stack" onsubmit="enrol360(event)">
 <label>Student ID<input name="uid" required pattern="[0-9]{3,16}"></label>
 <label>Display name<input name="name" maxlength="60" required></label>
 <label>Semester<input type="number" name="semester" min="1" max="12" required></label>
 <label>Course code<input name="course" list="courses360" required></label><datalist id="courses360">${select360(courses)}</datalist>
 <label>Attendance %<input name="attendance" type="number" min="0" max="100" required></label>
 <label><input style="width:auto" name="kt" type="checkbox"> Active KT</label><button class="primary">Save enrolment</button></form></section>`:''}
 ${student?'':`<section class="panel stack"><h2>Class roster</h2><input placeholder="Filter by name, ID, semester or course" oninput="for(const r of $('class360').children)r.hidden=!r.textContent.toLowerCase().includes(this.value.toLowerCase())"><div id="class360">${data.roster.map(r=>{const u=profiles.find(x=>x.uid===r.student_id);return `<p>${esc(r.student_id)} · ${esc(u?.name)} · Semester ${u?.semester||'unset'} · ${esc(r.course)} · ${r.attendance}% · ${r.kt?'Active KT':'Clear'}</p>`}).join('')}</div></section>`}`
}
async function password360(e){
 e.preventDefault();let d=fields360(e.target);if(d.confirm!==d.password)return toast('Passwords must match.')
 const user=d.user||data.user
 if(admin&&!confirm('Set a new password for '+user+'?'))return
 await api('/twin/password',{user,password:d.password});e.target.reset()
 if(user===data.user)location.reload();else toast('Password saved for '+user)
}
async function enrol360(e){
 e.preventDefault();const d=fields360(e.target)
 if(!confirm('Save student '+d.uid+' in '+d.course+'? Existing profile and attendance values will be updated.'))return
 await api('/twin/enrol',{...d,kt:!!d.kt});await refresh('Accounts');toast('Saved. Set a password for new students.')
}
function banner360(){
 const n=profile360.events.filter(x=>x.active).length
 const due=profile360.plan.filter(x=>x.remind&&!x.done&&x.due<=localday360()).length
 if(!n&&!due)return
 $('content').insertAdjacentHTML('afterbegin',`<section class="note row between"><b>Reminders</b>${n?link('Notices',n+' published updates'):''}${due?link('Progress',due+' study tasks due'):''}</section>`)
}
function events360(){
 return `${admin?`<form class="panel stack" onsubmit="send360(event)"><h2>Publish a schedule or circular</h2><small>Use the same course, semester, type and title to replace an earlier version. Check the source and enter the date in campus time.</small>
 <label>Course<select name="course">${select360(courses)}</select></label><label>Semester · 0 for all<input type="number" name="semester" min="0" max="12" value="0" required></label>
 <label>Type<select name="kind">${select360(['Exam','Syllabus','Assignment','Circular'])}</select></label>
 <label>Title<input name="title" required maxlength="150"></label><label>Date and time<input type="datetime-local" name="due" required></label>
 <label>Optional typed PDF<input type="file" accept=".pdf" onchange="import360(this,true)"></label>
 <label>Source page<input name="page" type="number" min="1" max="150" value="1" required></label>
 <label>Verified text from that page<textarea name="source" maxlength="15000" required></textarea></label>
 <label><input type="checkbox" style="width:auto" name="kt"> Active KT only</label><button class="primary">Preview recipients</button></form>`:''}
 ${profile360.events.map(x=>`<section class="panel stack"><small>${esc(x.course)} · ${esc(x.kind)} · v${x.version} · Page ${x.page} · ${x.active?'Published':'Archived'}</small><h2>${esc(x.title)}</h2><b>${esc(x.due.replace('T',' '))} IST</b><div class="text">${esc(x.source)}</div>${admin?`<small>Sent to ${esc(x.audience)}</small>${x.active?`<button onclick="cancel360(${x.id})">Withdraw</button>`:''}`:''}</section>`).join('')}`
}
async function cancel360(id){if(confirm('Withdraw this version?')){await api('/twin/cancel/'+id,{});await refresh('Notices')}}
async function send360(e){
 e.preventDefault();const d=fields360(e.target);d.kt=!!d.kt
 const r=await api('/twin/events',d)
 if(!r.people.length)return toast('No eligible students.')
 if(!confirm('Publish '+d.title+' for '+d.due+' to '+r.people.join(', ')+'?'))return
 const out=await api('/twin/events',{...d,preview:r.preview});await refresh('Notices');toast(out.status)
}
async function import360(input,eventMode=false){
 const file=input.files[0];if(!file)return
 if(!eventMode&&!file.name.toLowerCase().endsWith('.pdf'))return importText(input)
 const form=input.form,field=form.elements[eventMode?'source':'body']
 if(field.value&&!confirm('Replace the current text?'))return
 if(file.size>5242880)return toast('PDF limit is 5 MB.')
 const b=form.querySelector('button.primary');b.disabled=true
 try{
 const r=await fetch('/twin/pdf',{method:'POST',headers:{Authorization:'Bearer '+token},body:file}),d=await r.json()
 if(!r.ok)return toast(d.detail)
 const missing=d.pages.map((t,i)=>t?'':i+1).filter(Boolean)
 if(missing.length)alert('Manually check unreadable pages: '+missing.join(', '))
 if(eventMode){
 const page=Number(prompt('Which source page? 1 to '+d.pages.length,'1'));if(!d.pages[page-1])return
 form.elements.page.value=page;field.value=d.pages[page-1]
 }else field.value=d.pages.join('\n')
 toast('Review the extracted text before submitting. Only the text will be saved.')
 }finally{b.disabled=false}
}
function count360(q){
 const words=['zero','one','two','three','four','five','six','seven','eight','nine','ten']
 const m=q.match(/\b(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b[\s-]+(?:(?:easy|hard|important|medium|practice|short|multiple[ -]choice|exam|most|imp)\s+)*(?:mcqs?|questions?|quiz questions?)\b/i)
 return m?(/^\d/.test(m[1])?Number(m[1]):words.indexOf(m[1].toLowerCase())):null
}
function courseForQuiz360(q){
 const found=[]
 if(/\b(?:dbms|database management systems?)\b/i.test(q))found.push('DBMS')
 if(/\b(?:cn|computer networks?|computer networking)\b/i.test(q))found.push('CN')
 return found.length===1?courses.find(c=>c.toUpperCase()===found[0])||'':''
}
function history360(topics){
 return `${topics.map(g=>{let a=g[0],b=g[1],delta=b?Math.round(100*(a.score/a.total-b.score/b.total)):0;return `<details><summary>${esc(a.course||'General')} · ${esc(a.topic)} · ${a.score}/${a.total} ${b?' · '+(delta>0?'+':'')+delta+' percentage points':''}</summary>${g.map(x=>`<p>${esc(x.taken)} UTC · ${x.score}/${x.total}</p>`).join('')}</details>`}).join('')||'No data yet. Try an interactive quiz in Study chat.'}`
}
function topics360(){
 const groups=new Map()
 for(const row of profile360.practice){
 const a=row.course?row:{...row,course:courseForQuiz360(row.topic)}
 const key=JSON.stringify([a.course,a.topic])
 if(!groups.has(key))groups.set(key,[])
 groups.get(key).push(a)
 }
 return [...groups.values()].sort((a,b)=>a[0].score/a[0].total-b[0].score/b[0].total)
}
function progress360(){
 const topics=topics360()
 return `<h1>My learning twin</h1><section class="panel stack"><h2>Academic progress</h2>${data.roster.map(r=>{
 const marks=data.answers.filter(a=>a.grade!=null&&data.tasks.find(t=>t.id===a.task)?.course===r.course)
 const total=marks.reduce((n,a)=>n+data.tasks.find(t=>t.id===a.task).maximum,0)
 return `<article><div class="row between"><h3>${esc(r.course)}</h3>${pill(r.kt?'Active KT':'Clear',r.kt?'orange':'green')}</div><p>Attendance ${r.attendance}% · Approved marks ${total?marks.reduce((n,a)=>n+a.grade,0)+' / '+total:'pending'}</p>${bar(r.attendance)}</article>`}).join('')}</section>
 <section class="panel stack"><h2>Practice history</h2><small>Sorted by latest score, lowest first. Practice does not change grades.</small>
 <div id="scoreHistory360">${history360(topics)}</div>
 ${link('Study chat','Open course notes and quizzes')}</section>
 <section class="panel stack"><h2>Study plan</h2><p>Start with the lowest recent practice score or an unfinished assignment. Adjust the suggestion before saving.</p>
 <form class="stack" onsubmit="plan360(event)"><label>Course<select name="course" onchange="suggest360(this.form)">${select360(courses,topics.find(g=>courses.includes(g[0].course))?.[0].course)}</select></label>
 <label>Exam date<input name="exam" type="date" min="${localday360()}" required></label>
 <label>Available minutes today<input name="budget" type="number" min="5" max="240" value="30"></label>
 <button type="button" onclick="suggest360(this.form)">Suggest a revision task</button><label>Revision task<input name="activity" required maxlength="240"></label><label>Minutes<input type="number" name="minutes" required min="5" max="240" value="30"></label><label>Study on<input type="date" name="due" required></label>
 <label><input type="checkbox" name="remind" style="width:auto"> Remind me on Overview</label><button class="primary">Save study task</button></form>
 ${profile360.plan.map(p=>`<div class="note stack"><b>${esc(p.course)} · ${esc(p.due)} · ${p.minutes} min</b><span>${p.done?'✓ ':''}${esc(p.activity)}</span><div class="row"><button onclick="update360(${p.id},false)">${p.done?'Reopen':'Complete'}</button><button onclick="update360(${p.id},true)">Edit task</button></div></div>`).join('')}</section>`
}
function suggest360(f){
 const d=f.elements,c=d.course.value,g=topics360().find(g=>g[0].course===c)?.[0]
 const open=data.tasks.find(t=>t.course===c&&!data.answers.some(a=>a.task===t.id))
 const days=Math.round((Date.parse(d.exam.value)-Date.parse(localday360()))/86400000)
 if(!Number.isFinite(days)||days<0)return toast('Select an upcoming exam date.')
 d.minutes.value=Math.min(+d.budget.value,days<=1?20:45)
 d.activity.value=(days<=1?'Recall key points for ':'Review and practise ')+(g?.topic||open?.title||c).slice(0,190)
 d.due.value=localday360()
}
async function plan360(e){e.preventDefault();const d=fields360(e.target);if(d.due>d.exam||+d.minutes>+d.budget)return toast('Check your study date and time budget.');await api('/twin/plan',{...d,remind:!!d.remind});await refresh('Progress')}
async function update360(id,edit){
 let d={...profile360.plan.find(r=>r.id===id)}
 if(edit){d.activity=prompt('Edit study task',d.activity);if(!d.activity)return}else d.done=!d.done
 await api('/twin/plan',d);await refresh('Progress')
}
