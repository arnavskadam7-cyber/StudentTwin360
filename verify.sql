-- Read only. Run after a test class, assignment approval and exam entry.
SELECT m.id,m.title,m.course,m.published,length(m.transcript) AS transcript_chars,
 count(p.part) AS saved_parts,coalesce(sum(p.bytes),0) AS saved_bytes,
 count(o.id) AS objects_in_bucket
FROM twin_live.sessions360 m
LEFT JOIN twin_live.recording_parts p ON p.meeting_id=m.id AND p.recording=m.video
LEFT JOIN storage.objects o ON o.bucket_id='lecture-recordings' AND o.name=p.object_path
GROUP BY m.id ORDER BY m.id DESC;
SELECT * FROM twin_live.attendance_summary ORDER BY first_join DESC;
SELECT a.student,t.course,t.title,a.grade,coalesce(k.maximum,10) AS maximum
FROM twin_live.answers a JOIN twin_live.tasks t ON a.task=t.id LEFT JOIN twin_live.task_marking k ON k.task=t.id;
SELECT student,course,exam,marks,maximum,to_timestamp(updated) AS saved_at FROM twin_live.exam_marks;
SELECT * FROM twin_live.grade_history ORDER BY change_id DESC LIMIT 20;
-- The last result gives a compact check if the SQL Editor only shows one grid.
SELECT (SELECT count(*) FROM twin_live.sessions360) AS meetings,
(SELECT count(*) FROM twin_live.meeting_attendance) AS visits,
(SELECT count(*) FROM twin_live.exam_marks) AS exam_results,
(SELECT count(grade) FROM twin_live.answers) AS approved,
(SELECT count(*) FROM twin_live.grade_history) AS grade_changes,
(SELECT count(*) FROM twin_live.sessions360 WHERE transcript<>'') AS transcripts,
(SELECT count(*) FROM twin_live.recording_parts) AS parts,
(SELECT count(*) FROM twin_live.recording_parts p LEFT JOIN storage.objects o ON o.bucket_id='lecture-recordings' AND o.name=p.object_path WHERE o.id IS NULL) AS missing_objects;
