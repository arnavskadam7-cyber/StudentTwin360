async function monitor360(){
 const root=$('monitor360')
 if(!root)return
 root.textContent='Checking current enrolments…'
 try{
 const rows=await api('/twin/monitor')
 if(!root.isConnected)return
 root.innerHTML=`<div class="row between"><h2>Live student monitoring</h2><button id="reloadLive">Refresh</button><button class="primary" id="exportLive">Download CSV</button></div>
 <p>Demo review priorities · Low for zero flags, Medium for one, High for two or more. Each active KT, attendance below 75%, or approved assignment average below 40% adds one flag. Missing grades are excluded.</p>
 <small>Each course is checked separately. Unsubmitted tasks have no recorded deadline. Review the evidence with the student before acting.</small>
 <div class="row"><input id="findLive" placeholder="Student ID, name or course" aria-label="Search enrolments"><select id="levelLive" aria-label="Priority"><option value="">All priorities</option><option>High</option><option>Medium</option><option>Low</option></select></div>
 <div class="stack" id="liveCards"></div><h2>Historical model results</h2>`
 const cards=$('liveCards'),search=$('findLive'),level=$('levelLive')
 $('reloadLive').onclick=monitor360
 $('exportLive').disabled=!rows.length
 $('exportLive').onclick=()=>{
 const cell=v=>{let s=String(v??'');if(/^\s*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'}
 const csv=[Object.keys(rows[0]),...rows.map(r=>Object.values(r))].map(a=>a.map(cell).join(',')).join('\r\n')
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv'}));a.download='StudentTwin360_all_enrolments.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
 }
 function render(){
 cards.replaceChildren()
 for(const r of rows){
 if(level.value&&r.priority!==level.value)continue
 if(![r.student,r.name,r.course].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()))continue
 const box=document.createElement('section')
 box.className='panel stack'
 box.innerHTML=`<div class="row between"><h3>${esc(r.student)} · ${esc(r.name||'')} · ${esc(r.course)}</h3><strong style="color:${{High:'#af2535',Medium:'#965000',Low:'#006559'}[r.priority]}">${r.priority} priority</strong></div>
 <p>Attendance ${r.attendance==null?'unavailable':r.attendance+'%'} · Approved average ${r.average==null?'unavailable':r.average+'%'} · ${r.graded} graded · ${r.pending} awaiting review · ${r.missing} unsubmitted</p>
 <b>${esc(r.reasons)}</b><p>${esc(r.next_step)}</p>
 <small>${r.status?esc(r.status+' · '+r.staff+' · '+r.updated)+' UTC':'No follow-up recorded'}</small>
 <label>Faculty follow-up<select>${select360(['Open','Contacted','Follow-up booked','Closed'],r.status)}</select></label><button>Save status</button>`
 const btn=box.querySelector('button')
 btn.onclick=async()=>{btn.disabled=true;try{await api('/twin/support',{student:r.student,course:r.course,status:box.querySelector('select').value});if(root.isConnected)await monitor360()}finally{btn.disabled=false}}
 cards.append(box)
 }
 if(!cards.children.length)cards.textContent='No matching enrolments.'
 }
 search.oninput=level.onchange=render;render()
 }catch(e){root.textContent='Monitoring unavailable. '+e.message}
}
