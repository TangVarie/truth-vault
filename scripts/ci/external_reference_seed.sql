INSERT INTO truth_vault.external_notes (note_id, category, keyword, body, liked, run_id) VALUES
  ('CI_X1','A','k','x',100,'r'), ('CI_X2','A','k','x',50,'r'), ('CI_X3','A','k','x',10,'r'), ('CI_X4','A','k','x',5,'r'), ('CI_XB1','B','k','x',999,'r'), ('CI_XB2','B','k','x',999,'r');
INSERT INTO truth_vault.note_feature_answers (subject_type, subject_id, question_id, question_version, bank_version, bank_sha256, extractor, run_tag, answer) VALUES
  ('external_note','CI_X1','q1',1,'v','s','jev:1.13.0','external','是'), ('external_note','CI_X2','q1',1,'v','s','jev:1.13.0','external','是'),
  ('external_note','CI_X3','q1',1,'v','s','jev:1.13.0','external','否'), ('external_note','CI_X4','q1',1,'v','s','jev:1.13.0','external','否'),
  ('comment','CI_C1','q1',1,'v','s','jev:1.13.0','primary','是'), ('ssll_sample','r:c:g:1','q1',1,'v','s','jev:1.13.0','primary','否');
DO $$ BEGIN
    INSERT INTO truth_vault.note_feature_answers (subject_type, subject_id, question_id, question_version, bank_version, bank_sha256, extractor, run_tag)
    VALUES ('bogus','x','q1',1,'v','s','e','primary');
    RAISE EXCEPTION 'subject_type CHECK 没拒 bogus';
EXCEPTION WHEN check_violation THEN RAISE NOTICE 'subject_type CHECK OK';
END $$;
