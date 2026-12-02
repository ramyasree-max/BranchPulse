-- OPTIONAL PRACTICE: CREATE, INSERT, UPDATE AND DELETE
-- Uses a separate table so the real transaction data remains untouched.
CREATE TABLE IF NOT EXISTS demo_notes (
    note_id INTEGER PRIMARY KEY,
    note_text VARCHAR(100) NOT NULL
);

INSERT INTO demo_notes (note_id, note_text) VALUES (1, 'First practice note')
ON CONFLICT (note_id) DO NOTHING;
SELECT * FROM demo_notes;
UPDATE demo_notes SET note_text = 'Updated practice note' WHERE note_id = 1;
SELECT * FROM demo_notes;
DELETE FROM demo_notes WHERE note_id = 1;
DROP TABLE demo_notes;
