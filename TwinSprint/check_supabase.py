"""Run in a terminal. No credentials saved, no portal imports or writes."""
import re
from getpass import getpass
from urllib.parse import urlsplit

def target(uri):
    u = urlsplit(uri.strip().replace('[YOUR-PASSWORD]', 'placeholder'))
    if (u.scheme not in ('postgresql','postgres') or u.port != 5432
        or not re.fullmatch(r'[a-z0-9-]+\.pooler\.supabase\.com', u.hostname or '')
        or not re.fullmatch(r'postgres\.[a-z0-9]+', u.username or '')
        or u.path != '/postgres'):
        raise ValueError
    return dict(host=u.hostname,user=u.username,port=5432,dbname='postgres')

def main():
    try:
        import psycopg
    except ImportError:
        raise SystemExit(r'Install with .venv\Scripts\python.exe -m pip install "psycopg[binary]"')
    try:
        params = target(input('Session pooler URI (keep the password placeholder): '))
    except ValueError:
        raise SystemExit('Check the Session pooler URI. Copy the original template with port 5432.')
    password = getpass('Supabase database password (hidden): ')
    if not password:
        raise SystemExit('No password entered.')
    try:
        with psycopg.connect(**params, password=password, sslmode='require',
                             connect_timeout=10, autocommit=True) as db:
            db.execute('BEGIN READ ONLY')
            result = db.execute('SELECT 1').fetchone()
            db.execute('ROLLBACK')
            if result == (1,):
                print('Connected to Supabase. Read-only test passed.')
            else:
                raise SystemExit('Unexpected query result.')
    except psycopg.Error as exc:
        msg = str(exc).lower()
        if 'password authentication' in msg:
            raise SystemExit('Authentication failed. Check the database password and project.')
        if 'tenant' in msg or 'user not found' in msg:
            raise SystemExit('Check the project and Session pooler URI.')
        raise SystemExit('Connection failed. Check network, port 5432 and project status. Error type: '+type(exc).__name__)

if __name__ == '__main__':
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit('Cancelled.')
