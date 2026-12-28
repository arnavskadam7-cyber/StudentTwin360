"""Use the existing TwinSprint database and settings. Never silently create a new portal."""
from pathlib import Path
import os,runpy,sqlite3
from contextlib import closing
root=Path(__file__).resolve().parent
parent=root.parent
db=parent/'portal.db'
if not db.is_file() or not (parent/'faculty_marks.py').exists():
    raise SystemExit('Place the extracted Twin360 folder directly inside TwinSprint beside portal.db and faculty_marks.py.')
with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as conn:
    if not {'answers','roster','tasks'}<={r[0] for r in conn.execute("select name from sqlite_master where type='table'")}:
        raise SystemExit('Unexpected database. No update made.')
os.environ.update(TWIN_DB=str(db),TWIN_ENV_PATH=str(parent.parent/'.env'),TWIN_MEDIA_PATH=str(parent/'course_media'))
runpy.run_path(str(root/'twin.py'),run_name='__main__')
