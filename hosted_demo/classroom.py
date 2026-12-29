"""Single-process, temporary WebRTC signalling. No media is sent to these routes."""
from threading import Lock
from time import monotonic,time
from secrets import token_hex
from contextlib import closing
from fastapi import Request, HTTPException
from pydantic import BaseModel,Field

class Signal(BaseModel):
    action:str
    key:str=Field('',max_length=40)
    peer:str=Field('',max_length=40)
    sdp:str=Field('',max_length=65536)

def install(app,connect,check_session):
    rooms={}
    lock=Lock()
    def close_visits(members,why):
        with closing(connect()) as db,db:
            for v in members:
                if not v['host']:
                    db.execute('UPDATE meeting_attendance SET left_at=?,reason=? WHERE visit=? AND left_at IS NULL',
                        (v['stamp'] if why=='timeout' else int(time()),why,v['visit']))
    def expire():
        now=monotonic()
        for i,r in list(rooms.items()):
            for k,v in list(r.items()):
                if now-v['time']>35:
                    close_visits([v],'timeout')
                    del r[k]
            if not any(v['host'] for v in r.values()):
                close_visits(r.values(),'timeout')
                del rooms[i]
    def sweep():
        with lock:expire()
        with closing(connect()) as db,db:
            db.execute("UPDATE meeting_attendance SET left_at=last_seen,reason='timeout' WHERE left_at IS NULL AND last_seen<?",(int(time())-60,))
    app.state.sweep=sweep
    @app.post('/twin/room/{mid}')
    def signal(mid:int,x:Signal,request:Request):
        uid=request.state.uid
        host=uid=='faculty'
        if uid=='admin':raise HTTPException(403,'Faculty or enrolled students only.')
        with closing(connect()) as db:check_session(db,mid,uid)
        with lock:
            now=monotonic()
            expire()
            room=rooms.get(mid,{})
            if x.action=='join':
                if not host and not room:raise HTTPException(409,'Faculty has not started this class.')
                if any(v['uid']==uid for v in room.values()):raise HTTPException(409,'Already connected. Close the other session or wait 35 seconds.')
                if len(room)>=7:raise HTTPException(409,'Demo room full.')
                k=token_hex(16)
                visit=token_hex(16)
                stamp=int(time())
                if not host:
                    with closing(connect()) as db,db:
                        db.execute('INSERT INTO meeting_attendance(visit,meeting_id,student,joined_at,last_seen) VALUES(?,?,?,?,?)',(visit,mid,uid,stamp,stamp))
                room[k]=dict(uid=uid,host=host,time=now,inbox=[],stamp=stamp,visit=visit)
                rooms[mid]=room
                return {'key':k}
            me=room.get(x.key)
            if not me or me['uid']!=uid:raise HTTPException(410,'Room closed. Join again.')
            me['time']=now
            if not host and int(time())-me['stamp']>=10:
                with closing(connect()) as db,db:
                    db.execute('UPDATE meeting_attendance SET last_seen=? WHERE visit=? AND left_at IS NULL',(int(time()),me['visit']))
                me['stamp']=int(time())
            if x.action=='leave':
                close_visits(room.values() if host else [me],'ended' if host else 'left')
                if host:del rooms[mid]
                else:del room[x.key]
                return {}
            if x.action=='poll':
                msgs,me['inbox']=me['inbox'],[]
                return dict(peers={k:v['uid'] for k,v in room.items() if v['host']!=host},messages=msgs)
            dest=room.get(x.peer)
            if not dest or dest['host']==host or x.action!=('offer' if host else 'answer') or not x.sdp:
                raise HTTPException(400,'Peer unavailable.')
            dest['inbox']=[m for m in dest['inbox'] if m['peer']!=x.key]+[dict(peer=x.key,type=x.action,sdp=x.sdp)]
            return {}
