function classroomControls(el,x){
 const panel=document.createElement('section'),host=faculty
 panel.className='stack'
 el.children[1].after(panel)
 if(x.video){
  const download=document.createElement('button')
  download.textContent='Download recording'
  download.onclick=async()=>saveBlob(await blobAccess('/campus/video/'+x.id),'lecture-'+x.id+'.webm')
  el.children[1].append(download)
 }
 if(!host&&!student)return
 panel.innerHTML=`<div class="row"><button class="solid enter">${host?'Open camera studio':'Join live class'}</button></div>
 <small>${host?'Preview privately before going live. Up to six students. Use headphones.':'Join with camera and microphone off. If enabled, your media goes to faculty only.'}</small>
 <div class="studio" hidden style="background:#14223b;color:white;border-radius:16px;padding:16px">
 <div class="stack"><strong class="state" role="status"></strong>
 <div class="stage"></div>
 <video class="self" autoplay playsinline muted hidden style="width:180px;border-radius:10px"></video>
 <div class="row"><button class="cam">Camera on</button><button class="micBtn">Mic on</button>
 ${host?'<button class="share">Share screen</button><button class="live">Go live</button>':''}
 <button class="leave">${host?'End session':'Leave class'}</button></div>
 <div class="peers" style="display:flex;gap:10px;flex-wrap:wrap"></div>
 </div></div>`
 const get=s=>panel.querySelector('.'+s),studio=get('studio'),state=get('state')
 let cam,mic,screen,ctx,mix,out,canvas,frame,rec,key='',timer,active=false,ending=false
 const peers=new Map(),self=get('self')
 const stop=s=>s?.getTracks().forEach(t=>t.stop())
 const send=(action,extra={})=>api('/twin/room/'+x.id,{action,key,...extra})
 const message=s=>state.textContent=s
 const status=()=>message((rec?'● Recording faculty presentation · ':'')+(key?(host?'Live · '+peers.size+' joined':'Joined · Faculty view'):'Private preview · Click Go live to let students join'))
 const video=()=>Object.assign(document.createElement('video'),{muted:true,playsInline:true,autoplay:true})
 const display=video()
 function paint(){
  if(!active)return
  const g=canvas.getContext('2d')
  g.fillStyle='#091428';g.fillRect(0,0,960,540)
  g.fillStyle='white';g.font='24px sans-serif';g.textAlign='center';g.fillText('Camera off',480,270)
  function fit(v,w,h,left,top){
   if(!v.videoWidth||v.readyState<2)return
   const scale=Math.min(w/v.videoWidth,h/v.videoHeight),a=v.videoWidth*scale,b=v.videoHeight*scale
   g.drawImage(v,left+(w-a)/2,top+(h-b)/2,a,b)
  }
  if(screen)fit(display,960,540,0,0)
  if(cam)screen?fit(self,230,155,712,367):fit(self,960,540,0,0)
 }
 function audio(s){
  if(host&&s.getAudioTracks().length)ctx.createMediaStreamSource(s).connect(mix)
 }
 async function toggle(kind){
  const camera=kind==='video',btn=get(camera?'cam':'micBtn')
  btn.disabled=true
  try{
   let s=camera?cam:mic
   if(s){stop(s);s=null}
   else{
    s=await navigator.mediaDevices.getUserMedia({[kind]:true})
    if(!active){stop(s);return}
    s.getTracks()[0].onended=()=>{if((camera?cam:mic)===s)btn.click()}
   }
   if(camera){cam=s;self.srcObject=s;self.hidden=host||!s;if(s)await self.play()}
   else{mic=s;if(s)audio(s)}
   btn.textContent=(camera?'Camera ':'Mic ')+(s?'off':'on')
   if(!host)for(const pc of peers.values()){
    const tr=pc.getTransceivers().find(t=>t.receiver.track.kind===kind)
    if(tr)await tr.sender.replaceTrack(s?.getTracks()[0]||null)
   }
   status()
  }catch(e){message(e.message)}finally{btn.disabled=false}
 }
 get('cam').onclick=()=>toggle('video')
 get('micBtn').onclick=()=>toggle('audio')
 function drop(k){const pc=peers.get(k);if(pc){pc.close();pc.tile.remove();peers.delete(k)}}
 async function describe(pc,k){
  await pc.setLocalDescription()
  if(pc.iceGatheringState!=='complete')await new Promise(resolve=>{
   const t=setTimeout(resolve,4000)
   pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete'){clearTimeout(t);resolve()}}
  })
  if(active&&peers.get(k)===pc)await send(pc.localDescription.type,{peer:k,sdp:pc.localDescription.sdp})
 }
 function peer(k,name){
  const pc=new RTCPeerConnection({iceServers:[]}),v=video(),stream=new MediaStream()
  peers.set(k,pc)
  pc.tile=document.createElement('div')
  pc.tile.style.width=host?'200px':'100%'
  const label=document.createElement('div')
  label.textContent=name+' · Connecting'
  pc.tile.append(label,v)
  get('peers').append(pc.tile)
  v.style.cssText='width:100%;background:black;border-radius:8px;max-height:55vh'
  v.muted=false;v.controls=true;v.srcObject=stream
  pc.ontrack=e=>{stream.addTrack(e.track);v.play().catch(()=>{label.textContent=name+' · Press play'})}
  pc.onconnectionstatechange=()=>label.textContent=name+' · '+pc.connectionState
  if(host)out.getTracks().forEach(t=>pc.addTransceiver(t,{direction:'sendrecv',streams:[out]}))
  return pc
 }
 async function poll(){
  const id=key
  try{
   const r=await send('poll')
   if(!active||key!==id)return
   for(const k of peers.keys())if(!r.peers[k])drop(k)
   if(host)for(const [k,name] of Object.entries(r.peers))if(!peers.has(k)){
    describe(peer(k,name),k).catch(()=>drop(k))
   }
   for(const m of r.messages){
    if(!r.peers[m.peer])continue
    const pc=peers.get(m.peer)||peer(m.peer,'Faculty')
    await pc.setRemoteDescription({type:m.type,sdp:m.sdp})
    if(!host){
     for(const tr of pc.getTransceivers()){
      tr.direction='sendrecv'
      await tr.sender.replaceTrack((tr.receiver.track.kind==='video'?cam:mic)?.getTracks()[0]||null)
     }
     await describe(pc,m.peer)
    }
   }
   if(active&&key===id){status();timer=setTimeout(poll,1200)}
  }catch(e){if(active&&id===key){toast(e.message);finish()}}
 }
 let generation=0
 async function join(){
  const attempt=generation
  if(!host)get('cam').disabled=get('micBtn').disabled=true
  let r
  for(let n=0;active&&generation===attempt;n++){
   try{r=await send('join');break}
   catch(e){
    if(!active||generation!==attempt)return
    if(host||e.message!=='Faculty has not started this class.')throw e
    if(n>=60)throw Error('Faculty is still offline. Click Join live class to try again.')
    message('Waiting for faculty to go live. Retrying every 3 seconds for up to 3 minutes.')
    await new Promise(resolve=>setTimeout(resolve,3000))
   }
  }
  if(!r)return
  if(!active||generation!==attempt){await send('leave',{key:r.key});return}
  if(!host)get('cam').disabled=get('micBtn').disabled=false
  key=r.key;status();poll()
 }
 const record=document.createElement('button')
 if(host){
  get('share').onclick=async()=>{
   const btn=get('share')
   if(screen){stop(screen);screen=null;display.srcObject=null;btn.textContent='Share screen';return}
   try{
    const s=await navigator.mediaDevices.getDisplayMedia({video:true,audio:true})
    if(!active){stop(s);return}
    screen=s;display.srcObject=s;audio(s);await display.play()
    btn.textContent='Stop sharing'
    s.getVideoTracks()[0].onended=()=>{if(screen===s)btn.click()}
   }catch(e){message(e.message)}
  }
  get('live').onclick=async()=>{get('live').disabled=true;try{await join()}catch(e){message(e.message);get('live').disabled=false}}
  if(!x.video){
   const consent=el.querySelector('.consent')
   const info=document.createElement('div')
   info.textContent='Records your camera, shared content and enabled audio. Share only a separate lecture tab. Check consent below first.'
   get('leave').parentNode.before(info)
   get('leave').before(record)
   record.textContent='Start recording'
   record.onclick=()=>{
    if(rec)return finish()
    if(!consent.checked)return toast('Confirm consent below first.')
    if(!cam&&!screen)return message('Turn on the camera or share a lecture tab first.')
    if(!mic&&!screen?.getAudioTracks().length)return message('Enable the mic or share tab audio for transcription.')
    if(el.querySelector('textarea').value!==x.transcript)return message('Save your existing transcript before opening the studio.')
    try{
     const chunks=[];let bytes=0
     const writer=new MediaRecorder(out,{mimeType:'video/webm',videoBitsPerSecond:1100000})
     writer.ondataavailable=e=>{chunks.push(e.data);bytes+=e.data.size;if(bytes>495*1024**2)finish()}
     writer.onstop=async()=>{
      if(active)finish();const blob=new Blob(chunks,{type:'video/webm'})
      try{
       const r=await fetch('/campus/video/'+x.id+'?consent=true',{method:'POST',headers:{Authorization:'Bearer '+token},body:blob})
       if(!r.ok)throw Error((await r.json()).detail)
       await loadMeetings()
      }catch(e){saveBlob(URL.createObjectURL(blob),'lecture-backup.webm');toast(e.message);reset()}
      finally{capturing=false}
     }
     writer.start(1500);rec=writer;record.textContent='Stop, save and end';status()
    }catch(e){message(e.message)}
   }
  }
 }
 function reset(){
  studio.hidden=true;get('enter').disabled=false;get('stage').replaceChildren()
  get('cam').textContent='Camera on';get('micBtn').textContent='Mic on'
  if(host){get('live').disabled=false;get('share').textContent='Share screen';record.textContent='Start recording'}
  capturing=false;ending=false
 }
 function finish(){
  if(!active||ending)return
  generation++;ending=true;active=false
  clearTimeout(timer);clearInterval(frame)
  if(key)send('leave').catch(()=>{})
  key=''
  for(const k of peers.keys())drop(k)
  const saving=!!rec
  if(rec){message('Saving recording…');if(rec.state!=='inactive')rec.stop();rec=null}
  ;[cam,mic,screen,out].forEach(stop)
  cam=mic=screen=out=self.srcObject=display.srcObject=null
  ctx?.close();ctx=null
  if(!saving)reset()
 }
 get('leave').onclick=finish
 get('enter').onclick=async()=>{
  if(capturing)return toast('Finish your other session first.')
  capturing=active=true;studio.hidden=false;get('enter').disabled=true
  window.addEventListener('pagehide',finish,{once:true})
  try{
   if(!host){message('Joining…');await join();return}
   ctx=new AudioContext();await ctx.resume();mix=ctx.createMediaStreamDestination()
   canvas=document.createElement('canvas');canvas.width=960;canvas.height=540
   canvas.style.cssText='width:100%;max-height:48vh;object-fit:contain'
   get('stage').append(canvas);paint();frame=setInterval(paint,66)
   out=canvas.captureStream(15);out.addTrack(mix.stream.getAudioTracks()[0])
   await toggle('video')
  }catch(e){toast(e.message);finish()}
 }
}
