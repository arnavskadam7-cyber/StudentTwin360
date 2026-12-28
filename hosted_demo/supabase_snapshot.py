"""StudentTwin360 54.5.3. Preview and optionally copy fictional academic records to Supabase once."""
from getpass import getpass
import re
import sqlite3, os
from pathlib import Path
from contextlib import closing
from datetime import datetime
ROOT=Path(__file__).resolve().parent
SCHEMA="portal_academics"
# Fixed identifiers only. All values are bound parameters.
TABLES=[
("students","student_id text primary key",
 "SELECT DISTINCT student_id FROM roster ORDER BY student_id","student_id"),
("courses","course text primary key",
 "SELECT DISTINCT course FROM roster ORDER BY course","course"),
("roster","student_id text references students, course text references courses, attendance double precision check(attendance between 0 and 100), kt integer check(kt in (0,1)), submitted integer, total integer, primary key(student_id,course)",
 "SELECT student_id,course,attendance,kt,submitted,total FROM roster ORDER BY student_id,course","student_id,course"),
("tasks","id bigint primary key, course text references courses, title text, rubric text",
 "SELECT id,course,title,rubric FROM tasks ORDER BY id","id"),
("task_marking","task bigint primary key references tasks, maximum integer check(maximum>0), criteria text",
 "SELECT task,maximum,criteria FROM task_marking ORDER BY task","task"),
("answers","id bigint primary key, task bigint references tasks, student text references students, body text, suggestion integer, grade integer, unique(task,student)",
 "SELECT id,task,student,body,suggestion,grade FROM answers ORDER BY id","id"),
("published_feedback","answer_id bigint primary key references answers, feedback text, published_at text",
 "SELECT answer_id,feedback,published_at FROM published_feedback ORDER BY answer_id","answer_id")]
class Halt(Exception):pass

def read_rows(db):
    if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise Halt("SQLite integrity check failed.")
    rows={}
    for name,ddl,query,key in TABLES:
        try: rows[name]=db.execute(query).fetchall()
        except sqlite3.Error:raise Halt("Check the portal version and source table for "+name)
    if not rows["students"] or any(not v or not v.strip() for v, in rows["students"]):
        raise Halt("Missing roster or empty student ID.")
    if db.execute("""SELECT 1 FROM answers a JOIN tasks t ON a.task=t.id
        LEFT JOIN roster r ON r.course=t.course AND r.student_id=a.student
        LEFT JOIN task_marking m ON m.task=t.id
        WHERE r.student_id IS NULL OR a.grade<0 OR a.grade>COALESCE(m.maximum,10) LIMIT 1""").fetchone():
        raise Halt("Submission enrolment or grade needs review.")
    return rows

def copy_rows(cur,rows,pg=True):
    for name,ddl,query,key in TABLES:
        cur.execute(f"CREATE TABLE {name} ({ddl})")
        data=rows[name]
        if data:
            args=','.join(['%s' if pg else '?']*len(data[0]))
            cur.executemany(f"INSERT INTO {name} VALUES ({args})",data)
        # Compare every value independently of database collation.
        result=cur.execute(f"SELECT * FROM {name} ORDER BY {key}").fetchall()
        if len(result)!=len(data) or set(result)!=set(data):
            raise Halt("Verification failed for "+name)
    cur.execute("""CREATE VIEW student_results AS
        SELECT a.student AS student_id,t.course,t.id AS assignment_id,t.title,
        a.grade AS approved_mark,COALESCE(m.maximum,10) AS maximum,f.feedback
        FROM answers a JOIN tasks t ON t.id=a.task
        LEFT JOIN task_marking m ON m.task=t.id
        LEFT JOIN published_feedback f ON f.answer_id=a.id""")

def main():
    path=Path(os.environ.get("TWIN_DB",str(ROOT/"portal.db"))).resolve(strict=True)
    print("Read-only source:",path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as src:
        src.execute("BEGIN")
        data=read_rows(src)
        with closing(sqlite3.connect(":memory:")) as test:
            test.execute("PRAGMA foreign_keys=ON")
            copy_rows(test.cursor(),data,False)
        for name,values in data.items():print(f"{name:24} {len(values):6}")

        print("Approved grades:",sum(r[-1] is not None for r in data["answers"]))
        print("Local preview passed. Nothing uploaded.")
        print("Includes assignment texts, submissions, suggestions and feedback. Demo records only.")
        if input("Press Enter to stop or type CONNECT to check Supabase: ").strip()!="CONNECT":return
        import psycopg
        uri=input("Paste the Session pooler URI with its password placeholder: ").strip()
        match=re.fullmatch(r"postgres(?:ql)?://postgres\.([a-z0-9]{20}):\[YOUR-(?:DATABASE-)?PASSWORD\]@(aws-[0-9]+-ap-northeast-1\.pooler\.supabase\.com):5432/postgres",uri)
        if not match:raise Halt("Use the original Tokyo Session pooler template on port 5432. Leave the brackets intact.")
        ref,host=match.groups()
        print("Destination project:",ref,"in Tokyo. Compare this with your StudentTwin360 dashboard URL.")
        password=getpass("Supabase database password (hidden): ")
        if not password:raise Halt("No password entered.")
        with psycopg.connect(host=host,port=5432,dbname="postgres",user="postgres."+ref,
                             password=password,sslmode="require",connect_timeout=10,autocommit=True) as con:
            if con.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s",(SCHEMA,)).fetchone():
                raise Halt("portal_academics already exists. Nothing replaced.")
            if input("Only for approved fictional data. Type COPY to upload this snapshot or Enter to cancel: ").strip()!="COPY":return
            with con.transaction(),con.cursor() as cur:
                cur.execute("SET LOCAL lock_timeout='5s'")
                cur.execute("SET LOCAL statement_timeout='60s'")
                folder=ROOT/"private_backups"
                folder.mkdir(exist_ok=True)
                (folder/".gitignore").touch(exist_ok=True)
                with (folder/".gitignore").open("a",encoding="utf8") as f:f.write("\n*\n")
                backup=folder/("portal-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".db")
                with closing(sqlite3.connect(backup)) as dest:
                    src.backup(dest)
                    if read_rows(dest)!=data:raise Halt("Backup verification failed.")
                print("Private SQLite backup:",backup)
                cur.execute("CREATE SCHEMA portal_academics")
                cur.execute("REVOKE ALL ON SCHEMA portal_academics FROM PUBLIC, anon, authenticated")
                cur.execute("SET LOCAL search_path = portal_academics, pg_temp")
                copy_rows(cur,data)
                cur.execute("REVOKE ALL ON ALL TABLES IN SCHEMA portal_academics FROM PUBLIC, anon, authenticated")
                for name,*_ in TABLES:
                    cur.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
                for role in ("anon","authenticated"):
                    if cur.execute("SELECT has_schema_privilege(%s,'portal_academics','USAGE')",(role,)).fetchone()[0]:
                        raise Halt("Unexpected schema access. Rolling back.")
        print("Supabase snapshot committed and verified. Live marks still go to SQLite.")
if __name__=="__main__":
    try:main()
    except Halt as e:raise SystemExit(str(e))
    except FileNotFoundError:raise SystemExit("Source missing. Put this file beside portal.db in TwinSprint.")
    except ImportError:raise SystemExit('Install dependencies with python -m pip install "psycopg[binary]"')
    except Exception as e:
        print("Import could not be confirmed:",type(e).__name__,getattr(e,"sqlstate",""))
        raise SystemExit("Check the database connection, permissions and schema. No existing PostgreSQL tables were overwritten.")
