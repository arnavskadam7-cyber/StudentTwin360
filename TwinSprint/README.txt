StudentTwin360 | Manual lecture backup
Copy backup_lectures.py to TwinSprint beside portal.db. Use the existing Python environment with psycopg 3 (if missing, run python -m pip install "psycopg[binary]").
Create an empty private Storage bucket named lecture-recordings. Keep public access off and do not add public read policies. Use fictional demo content or obtain cloud storage permission from everyone involved.
Run python backup_lectures.py from TwinSprint. Enter one published ID. Use Connect > Session pooler (Tokyo), leaving the password placeholder intact. Check the displayed destination. Enter the secret key from Settings > API Keys and database password only at the local hidden prompts. Never commit keys or share screenshots of them.
The script verifies the entire video by downloading it, consuming bandwidth. It uploads one WebM up to 50 MB per run. Larger lectures need a resumable uploader. Retry the same ID after failures. Existing videos are never replaced. Repeating the backup refreshes metadata including the current transcript.
In SQL Editor run
SELECT meeting_id, title, object_path, verified_at FROM twin_backup.lectures ORDER BY verified_at DESC;
For recovery download the named object from the private bucket into course_media with its original filename. Keep a separate backup of portal.db for full portal recovery. Transcript text is in twin_backup.lectures. Do not expose this schema through the Data API.
This does not change local playback, grant student cloud access, run automatically or remove backups when lectures are unpublished. Manage retention separately in Storage and SQL. Offline tests use fake storage only. Run python test_backup.py beside the script to repeat them.
