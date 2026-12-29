# StudentTwin360 | Connect the Render demo to Supabase

This package targets the hosted_demo Python service. It is based on the saved Render project files with the Gemini key fix. It has not been deployed. The local TwinSprint app and old backup scripts remain independent. Use fictional records for acceptance testing.

## 1. Protect existing data

The current demo uses a temporary database and temporary recordings. Before any restart, export the gradebook, download recordings and copy transcripts and other records you need. If you need a complete historical migration, pause before redeploying and obtain a database and media export from the running instance. This release starts a fresh schema and does not import old data. Existing twin_backup.lectures and bucket objects remain separate. No watcher or laptop is required after deployment.

## 2. Review this branch

The supabase-classroom branch includes the application changes. No local copy or installer is required. Keep the existing Render service on its current version until you have configured the database and exported your data. To run the optional smoke test locally, use a Python 3.11 virtual environment at the repository root.

    python -m pip install -r hosted_demo\requirements.txt
    python test_portal.py

This test uses disposable SQLite, simulated video bytes and a stub transcript. It makes no Supabase changes. The real server defaults to PostgreSQL and fails startup if its database or private bucket check fails.

## 3. Provision once

In the existing StudentTwin360 Supabase project check that Storage → lecture-recordings is private. Keep its existing files. Do not add anonymous read or write policies. In SQL Editor open a new query and run all of setup.sql together as the project administrator. It requires a fresh twin_live schema and twin_app role. It creates a dedicated login and restricts the new schema to server access. Leave twin_live outside exposed Data API schemas. Copy the single generated password result into your password manager. Do not share the result, post screenshots of it or commit secrets. If the result is lost after successful creation, run only the final CREATE OR REPLACE FUNCTION pg_temp.provision360 through SELECT, omitting COMMIT, to rotate it, then update Render. Never drop a schema to retry.

## 4. Set Render variables

Open StudentTwin360 → Environment → Edit. Keep the current OWNER_PASSWORD, STUDENT_PASSWORD, GEMINI_API_KEY, GEMINI_MODEL if set, PYTHON_VERSION and OPENBLAS_NUM_THREADS. Add the following and use Save only if available. If saving causes an immediate restart, complete step 1 first.

| Name | Value |
|---|---|
| SUPABASE_REF | Project reference only, the 20 characters between /project/ and the next slash in the dashboard |
| POOLER_HOST | Connect → Session pooler, only the hostname after @ and before :5432. Your earlier screenshot showed aws-1-ap-northeast-1.pooler.supabase.com. Confirm it matches this project. |
| TWIN_DB_PASSWORD | Generated twin_app password from step 3. Use the raw value. |
| TWIN_STORAGE_KEY | A dedicated server secret beginning sb_secret_ from that same project, held only in Render. This is privileged across the project. Rotate on exposure. |
| TWIN_SEED_DEMO | yes to insert missing fictional roster entries on startup. Omit for an empty roster and enrol students via admin. |

Do not set TWIN_BACKEND to test-sqlite on Render. The passwords provision the initial accounts once. Subsequent app password changes persist. Admin, faculty and supervisor initially share OWNER_PASSWORD. Student 1001 starts with STUDENT_PASSWORD. Use unique individual accounts and separate privileged credentials before considering real records. Never give the owner login to a demo visitor.

## 5. Deploy

After exporting the existing demo data and configuring the environment, merge supabase-classroom into main on GitHub. Check that the latest main commit contains hosted_demo/database360.py.

In Render select Manual Deploy → Deploy latest commit if the push did not trigger a deployment. Keep root hosted_demo, build pip install -r requirements.txt and start uvicorn hosted:app --host 0.0.0.0 --port $PORT --workers 1. The existing extra google-genai build argument is fine. Use one process and one instance because room signalling is in memory. Use /health as the health check. Open https://studenttwin360.onrender.com/health and verify ok is true and backend is postgres. This confirms a database read only.

## 6. Verify end to end

1. Use separate browser profiles for faculty and enrolled student 1001. Under Records save a DBMS midterm mark, edit it, submit a test assignment as the student and approve it as faculty. Check the student view and grade_history.
2. Schedule a fresh meeting. Faculty opens the studio and goes live. Student joins via Join live class, leaves, rejoins and stays for 20 seconds. Confirm two visit rows and a single summary per student and meeting. Try closing the student tab without leaving and check timeout after about a minute. A connection is evidence of presence in the room, not proof the student was watching.
3. With all participants' permission, enable the faculty microphone and camera or shared tab. Check consent and optionally enable Gemini audio processing. Click Start recording. Speak for 30 seconds. Stop and keep the tab open through the upload. Review the transcript and publish. Check the course student's playback, audio, download and transcript. Verify a student outside the course cannot play it.
4. Run verify.sql in Supabase SQL Editor. Highlight individual statements to see each result. Missing objects should be zero and saved part count positive. Check Storage → lecture-recordings → live. Individual parts are pieces of a WebM. Use the portal to play the assembled recording.
5. Restart Render after saving the test data. Sign back in and check grades, visits, transcript and playback. Keep your original exports until all checks pass. On failure, inspect logs without sharing keys. Reverting the Git commit restores the old temporary app only. It cannot restore its earlier temporary files. Leave cloud data intact.

## What updates when

Website saves commit directly to PostgreSQL. Other open Records pages refresh roughly every ten seconds. Refresh other views to see edits. There is no bidirectional sync with local SQLite. Render sleep or a restart interrupts live rooms. Attendance begins at authenticated room entry. Polling updates last_seen about every ten seconds. Rejoining starts a separate visit. After disconnect a timeout uses the last observation. Watching replays does not count. No percentage or pass threshold is assumed. External Teams links open another service and are not tracked.

Start recording explicitly after consent. The studio includes faculty and shared audio when enabled. Student microphones are not separately archived. A tab recording can capture audible participants. The browser queues segments approximately every ten seconds, retries failed uploads and checks bytes before saving each manifest row. The server assembles segments on demand. Stop finalizes one recording per meeting. Closing early can leave incomplete private parts. Check for a fallback download if saving fails. Keep sessions short, below 495 MiB and within the two-hour login window. Upload time, browser memory, provider limits and available storage apply. A long transcript may time out. Retry with Generate Gemini draft or paste text and Save draft. Transcription uses temporary audio sent to Gemini with permission after recording. It is not live captioning. Unpublishing retains data.

Use only fictional data until permissions, recording consent, retention, backups, account isolation, network connectivity and provider terms have been reviewed. Login tokens, active WebRTC connections, unsaved typing, transient AI results and unselected chat history are temporary. Do not rely on generated feedback or transcripts without review.

## Data map

All names below are in twin_live unless otherwise stated.

| Table or view | Contents |
|---|---|
| twin_users | Account ID, name, semester, salted password hash and token revision |
| roster | Enrolments, course attendance percentage, KT and imported submission totals |
| tasks, task_marking | Assignment and rubric, maximum and criteria |
| answers, published_feedback | Submission text, suggestion if stored, approved grade and feedback |
| exam_marks | Current result per student, course and exam label, maximum, recorder and update time |
| grade_history | Changes to exam results and approved assignment grades |
| sessions360 | Meeting details, recording ID, transcript and publication status |
| recording_parts | Ordered private object paths, byte count and checksum |
| meeting_attendance | Visit, meeting, student, join, last observation, exit and reason |
| attendance_summary (view) | First join, last observation, visits, connected seconds and current status |
| notices, twin_events, twin_delivery | Notices, versioned alerts and intended recipients |
| practice360, twin_plan | Practice scores and study plans |
| study_history | Opt-in completed questions and answers by account |
| v54_study_pdfs | Study PDF bytes, extracted pages, course and owner |
| v54_study_selection, v54_study_additional_sources | Selected source documents for each account |
| v54_study_vectors | Cached embeddings when generated by an available encoder |
| twin_support, supervisor_log | Follow-up status and supervisor notes, due dates and metrics |
| supervisor_login, campus_migrations | Supervisor credential hash and migration bookkeeping |
| Storage bucket lecture-recordings/live/ | WebM parts including captured audio |
| twin_backup.lectures | Older backup metadata only |
