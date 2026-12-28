import backup_lectures as b, tempfile, sqlite3
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    root=Path(d).resolve()
    db=sqlite3.connect(root/'portal.db')
    db.execute('create table sessions360(id,course,title,starts,video,transcript,published)')
    name='b'*32+'.webm'
    for i in [0,1]:
        db.execute("insert into sessions360 values (?, 'DBMS', 'Test', '', ?, 'Text', ?)",(i,name,i))
    db.commit();db.close()
    (root/'course_media').mkdir()
    (root/'course_media'/name).write_bytes(b'\x1aE\xdf\xa3sample')
    store={}
    def fake(method,path,data=None):
        if path.startswith('bucket/'):return 200,b'{"public":false}'
        if method=='POST':
            if store:return 409,b''
            store[1]=data
            return 200,b''
        return 200,store[1]
    rows=b.rows(root)
    assert list(rows)==[1]
    assert b.backup(rows[1],root,fake)==b.backup(rows[1],root,fake)
    store[1]=b'corrupt'
    for api in [fake,lambda *args:(200,b'{"public":true}')]:
        try:b.backup(rows[1],root,api)
        except ValueError:pass
        else:raise AssertionError
    print('Offline checks passed')
