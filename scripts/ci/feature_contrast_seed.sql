SELECT 'truth_vault.note_feature_answers'::regclass, 'truth_vault.feature_validation'::regclass, 'truth_vault.content_scores'::regclass;
INSERT INTO truth_vault.note_feature_answers
  (subject_type, subject_id, question_id, question_version, bank_version, bank_sha256, extractor, run_tag, answer, invalid_reason) VALUES
  ('note','CI_V15_clean',    'q1',1,'fq-v0.1','sha','llm:m','primary','是',NULL),
  ('note','CI_V15_pa',       'q1',1,'fq-v0.1','sha','llm:m','primary','是',NULL),
  ('note','CI_V15_boost',    'q1',1,'fq-v0.1','sha','llm:m','primary','否',NULL),
  ('note','CI_V15_pa2',      'q1',1,'fq-v0.1','sha','llm:m','primary','否',NULL),
  ('note','CI_V15_a_rawnull','q1',1,'fq-v0.1','sha','llm:m','primary','否',NULL),
  ('note','CI_V15_b_tsnull', 'q1',1,'fq-v0.1','sha','llm:m','primary',NULL,'evidence_not_found'),
  ('note','CI_V15_b_tsnull', 'q1',1,'fq-v0.1','sha','llm:m','retest-1','是',NULL),
  ('note','CI_V15_infer',    'q1',1,'fq-v0.1','sha','llm:m','primary','是',NULL),
  ('note','CI_V15_fake',     'q1',1,'fq-v0.1','sha','llm:m','primary','是',NULL),
  -- q2 换一把问题库校验和: 同一题、同一 bank_version, sha 不同就是两份题面, 不许混在一个 2×2 里
  ('note','CI_V15_clean',    'q2',1,'fq-v0.1','sha', 'llm:m','primary','是',NULL),
  ('note','CI_V15_pa',       'q2',1,'fq-v0.1','sha', 'llm:m','primary','否',NULL),
  ('note','CI_V15_boost',    'q2',1,'fq-v0.1','sha2','llm:m','primary','是',NULL);
DO $$
BEGIN
    BEGIN
        INSERT INTO truth_vault.feature_validation (question_id,question_version,answer,bank_version,gate2_run,status)
        VALUES ('q1',1,'是','fq-v0.1','gate2-ci','maybe');
        RAISE EXCEPTION 'feature_validation.status CHECK did not reject bad value';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'feature_validation.status CHECK OK';
    END;
END $$;
INSERT INTO truth_vault.feature_validation (question_id,question_version,answer,bank_version,gate2_run,status,hypothesis)
VALUES ('q1',1,'是','fq-v0.1','gate2-ci','validated','+');
