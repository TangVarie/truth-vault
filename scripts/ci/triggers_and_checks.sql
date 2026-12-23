-- category CHECK rejects unknown values
DO $$
BEGIN
    BEGIN
        INSERT INTO truth_vault.projects (project_id, brand, product, category)
        VALUES ('CI_BAD', 'b', 'p', '医美');
        RAISE EXCEPTION 'category CHECK did not reject bad value';
    EXCEPTION WHEN check_violation THEN
        RAISE NOTICE 'category CHECK OK (rejected as expected)';
    END;
END $$;

-- Insert valid project + note
INSERT INTO truth_vault.projects (project_id, brand, product, category)
VALUES ('CI_OK', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content)
VALUES ('CI_OK_r1', 'CI_OK', 'content');

-- ingested_at preservation trigger
UPDATE truth_vault.notes SET ingested_at = '2000-01-01', body = 'x'
WHERE note_id = 'CI_OK_r1';
DO $$
DECLARE ts TIMESTAMP;
BEGIN
    SELECT ingested_at INTO ts FROM truth_vault.notes WHERE note_id='CI_OK_r1';
    IF ts < '2025-01-01' THEN
        RAISE EXCEPTION 'preserve_ingested_at trigger failed: ts=%', ts;
    END IF;
    RAISE NOTICE 'preserve_ingested_at trigger OK';
END $$;

-- era_tag generation
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, publish_time)
VALUES ('CI_OK_r2', 'CI_OK', 'rc', '2026-04-15');
DO $$
DECLARE et TEXT;
BEGIN
    SELECT era_tag INTO et FROM truth_vault.notes WHERE note_id='CI_OK_r2';
    IF et != '2026 Q2' THEN
        RAISE EXCEPTION 'era_tag wrong: %', et;
    END IF;
    RAISE NOTICE 'era_tag trigger OK';
END $$;

-- quarantine UNIQUE (project_id, feishu_record_id, reason): a second
-- insert with the same triple should be rejected. The Python wrapper
-- (quarantine_record) uses upsert(ignore_duplicates=True) so reruns
-- of sync_feishu on a still-broken record don't accumulate rows.
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason)
VALUES ('CI_OK', 'rec_q1', '{}', ARRAY['x'], 'undeclared_fields');
DO $$
BEGIN
    BEGIN
        INSERT INTO truth_vault.undeclared_fields_quarantine
            (project_id, feishu_record_id, raw_row, undeclared_field_names, reason)
        VALUES ('CI_OK', 'rec_q1', '{}', ARRAY['y'], 'undeclared_fields');
        RAISE EXCEPTION 'quarantine UNIQUE did not reject duplicate';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'quarantine UNIQUE OK (rejected duplicate as expected)';
    END;
END $$;
-- Different `reason` for the same record IS allowed (one row per
-- distinct failure mode)
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason)
VALUES ('CI_OK', 'rec_q1', '{}', ARRAY['z'], 'missing_required:raw_content');
DO $$
DECLARE n INT;
BEGIN
    SELECT COUNT(*) INTO n FROM truth_vault.undeclared_fields_quarantine
    WHERE project_id='CI_OK' AND feishu_record_id='rec_q1';
    IF n != 2 THEN
        RAISE EXCEPTION 'expected 2 quarantine rows (different reasons), got %', n;
    END IF;
    RAISE NOTICE 'quarantine allows distinct reasons (% rows for same record)', n;
END $$;

-- prepublish_evaluations partial UNIQUE (2026-05-22 audit P1/P2-4):
-- one human eval per autowriter_item_id. A second INSERT with same
-- (item_id, 'human') must be rejected with 23505. LLM evaluator_type
-- ('persona' / 'critic' / 'model') should still be allowed to write
-- multiple rows for the same item (different evaluation events).
DO $$
DECLARE
    test_item UUID := gen_random_uuid();
BEGIN
    INSERT INTO truth_vault.prepublish_evaluations
        (autowriter_item_id, evaluator_type, evaluator_id, decision)
    VALUES (test_item, 'human', 'u1', 'pass');
    BEGIN
        INSERT INTO truth_vault.prepublish_evaluations
            (autowriter_item_id, evaluator_type, evaluator_id, decision)
        VALUES (test_item, 'human', 'u2', 'revise');
        RAISE EXCEPTION 'prepublish_evaluations partial UNIQUE did not reject duplicate human eval';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'prepublish_evaluations partial UNIQUE OK (rejected duplicate human eval)';
    END;
    -- But persona / critic / model on the same item ARE allowed (event-style)
    INSERT INTO truth_vault.prepublish_evaluations
        (autowriter_item_id, evaluator_type, evaluator_id, decision)
    VALUES (test_item, 'persona', 'p1', 'pass'),
           (test_item, 'persona', 'p2', 'revise'),
           (test_item, 'critic', 'c1', 'pass');
    RAISE NOTICE 'prepublish_evaluations allows multiple LLM evaluator rows for same item';
END $$;

-- Non-partial unique index (default NULLS DISTINCT): non-null
-- feishu_record_id rows dedup (above), but NULL feishu_record_id is
-- treated as distinct, so anonymous rows coexist (can't be correlated
-- across runs anyway). Two such rows must both insert. (A partial index
-- WHERE feishu_record_id IS NOT NULL gives the same data semantics but
-- breaks PostgREST's predicateless ON CONFLICT → 42P10, so we use a
-- non-partial index instead — see notes_v1_2.sql.)
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason)
VALUES ('CI_OK', NULL, '{}', ARRAY['anon1'], 'undeclared_fields');
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason)
VALUES ('CI_OK', NULL, '{}', ARRAY['anon2'], 'undeclared_fields');
DO $$
DECLARE n INT;
BEGIN
    SELECT COUNT(*) INTO n FROM truth_vault.undeclared_fields_quarantine
    WHERE project_id='CI_OK' AND feishu_record_id IS NULL;
    IF n != 2 THEN
        RAISE EXCEPTION
            'non-partial NULLS DISTINCT index should let NULL feishu_record_id rows coexist, got % rows', n;
    END IF;
    RAISE NOTICE 'NULL feishu_record_id rows coexist under NULLS DISTINCT (% anonymous rows)', n;
END $$;

-- v_top_performing_accounts threshold + bao_rate
INSERT INTO truth_vault.accounts (account_id) VALUES ('acc_ci');
INSERT INTO truth_vault.notes (note_id, project_id, account_id, raw_content, tier) VALUES
    ('CI_OK_r3', 'CI_OK', 'acc_ci', 'c3', '爆'),
    ('CI_OK_r4', 'CI_OK', 'acc_ci', 'c4', '大爆'),
    ('CI_OK_r5', 'CI_OK', 'acc_ci', 'c5', '爆'),
    ('CI_OK_r6', 'CI_OK', 'acc_ci', 'c6', '趴'),
    ('CI_OK_r7', 'CI_OK', 'acc_ci', 'c7', '趴');
DO $$
DECLARE rate FLOAT;
BEGIN
    SELECT personal_bao_rate INTO rate
    FROM truth_vault.v_top_performing_accounts WHERE account_id='acc_ci';
    IF rate IS NULL OR ABS(rate - 0.6) > 0.0001 THEN
        RAISE EXCEPTION 'v_top_performing_accounts wrong rate: %', rate;
    END IF;
    RAISE NOTICE 'v_top_performing_accounts OK (rate=%)', rate;
END $$;

-- v_autowriter_injection_candidates view (D-036): eligibility filters
-- 数值推断 / 老笔记 / 无 aw 映射的 / 趴 都必须被过滤掉.
UPDATE truth_vault.projects
  SET mapping_to_autowriter_project_id = '00000000-0000-0000-0000-000000000001'::uuid
  WHERE project_id = 'CI_OK';
-- 几个 baokuan 测试各种 filter:
INSERT INTO truth_vault.notes
    (note_id, project_id, raw_content, tier, tier_source, publish_time, emotional_lever)
VALUES
    ('CI_v_recent_baoA', 'CI_OK', 'A', '大爆', '状态字段',
      NOW()::TIMESTAMP - INTERVAL '7 days', '焦虑撬动'),
    ('CI_v_recent_baoB', 'CI_OK', 'B', '爆',   '状态字段',
      NOW()::TIMESTAMP - INTERVAL '60 days', '造梦投射'),
    ('CI_v_numeric_only', 'CI_OK', 'C', '爆', '数值推断',
      NOW()::TIMESTAMP - INTERVAL '7 days', '焦虑撬动'),
    ('CI_v_too_old', 'CI_OK', 'D', '大爆', '状态字段',
      NOW()::TIMESTAMP - INTERVAL '400 days', '焦虑撬动'),
    ('CI_v_confirmed_numeric', 'CI_OK', 'F', '大爆', '人工补录',
      NOW()::TIMESTAMP - INTERVAL '14 days', '共鸣释放');
DO $$
DECLARE n INT; max_score FLOAT; numeric_present BOOLEAN; old_present BOOLEAN;
BEGIN
    -- Eligible count: A, B, F (3). C excluded (数值推断). D excluded (>12m).
    SELECT COUNT(*) INTO n FROM truth_vault.v_autowriter_injection_candidates
    WHERE project_id = 'CI_OK';
    IF n != 3 THEN
        RAISE EXCEPTION 'view should expose 3 candidates, got %', n;
    END IF;
    -- 数值推断 must NOT appear
    SELECT EXISTS (SELECT 1 FROM truth_vault.v_autowriter_injection_candidates
        WHERE note_id = 'CI_v_numeric_only') INTO numeric_present;
    IF numeric_present THEN
        RAISE EXCEPTION 'CI_v_numeric_only should be filtered out (数值推断)';
    END IF;
    -- > 12 months must NOT appear
    SELECT EXISTS (SELECT 1 FROM truth_vault.v_autowriter_injection_candidates
        WHERE note_id = 'CI_v_too_old') INTO old_present;
    IF old_present THEN
        RAISE EXCEPTION 'CI_v_too_old should be filtered out (>12 months)';
    END IF;
    -- Highest-score row is 大爆 + 状态字段 + recent (CI_v_recent_baoA)
    SELECT injection_score INTO max_score FROM truth_vault.v_autowriter_injection_candidates
    WHERE project_id = 'CI_OK' ORDER BY injection_score DESC LIMIT 1;
    IF max_score < 1.5 THEN
        RAISE EXCEPTION 'top score should be ≥1.5 (recent 大爆 状态字段); got %', max_score;
    END IF;
    RAISE NOTICE 'v_autowriter_injection_candidates OK (3 eligible, top score=%)', max_score;
END $$;

-- 人工补录 should ALSO be eligible (so operators can promote 数值推断
-- by changing tier_source — documented escape hatch)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM truth_vault.v_autowriter_injection_candidates
        WHERE note_id = 'CI_v_confirmed_numeric') THEN
        RAISE EXCEPTION 'CI_v_confirmed_numeric (人工补录) should be eligible';
    END IF;
    RAISE NOTICE 'tier_source=人工补录 promotion path OK';
END $$;

-- Project without aw mapping should not appear in view
INSERT INTO truth_vault.projects (project_id, brand, product, category)
    VALUES ('CI_NOAW', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes
    (note_id, project_id, raw_content, tier, tier_source, publish_time, emotional_lever)
VALUES ('CI_v_no_aw_map', 'CI_NOAW', 'X', '大爆', '状态字段',
        NOW()::TIMESTAMP - INTERVAL '7 days', '焦虑撬动');
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM truth_vault.v_autowriter_injection_candidates
        WHERE note_id = 'CI_v_no_aw_map') THEN
        RAISE EXCEPTION 'project without aw mapping should be filtered out';
    END IF;
    RAISE NOTICE 'mapping_to_autowriter_project_id IS NULL filter OK';
END $$;

-- audit_log: notes INSERT / UPDATE / DELETE 都应该留下行
INSERT INTO truth_vault.projects (project_id, brand, product, category)
VALUES ('CI_AUDIT', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content)
VALUES ('CI_AUDIT_r1', 'CI_AUDIT', 'content');
UPDATE truth_vault.notes SET body = 'updated' WHERE note_id = 'CI_AUDIT_r1';
UPDATE truth_vault.notes SET tier = '爆' WHERE note_id = 'CI_AUDIT_r1';
DELETE FROM truth_vault.notes WHERE note_id = 'CI_AUDIT_r1';
DO $$
DECLARE n_insert INT; n_update INT; n_delete INT;
BEGIN
    SELECT COUNT(*) INTO n_insert FROM truth_vault.audit_log
        WHERE row_id='CI_AUDIT_r1' AND operation='INSERT';
    SELECT COUNT(*) INTO n_update FROM truth_vault.audit_log
        WHERE row_id='CI_AUDIT_r1' AND operation='UPDATE';
    SELECT COUNT(*) INTO n_delete FROM truth_vault.audit_log
        WHERE row_id='CI_AUDIT_r1' AND operation='DELETE';
    IF n_insert != 1 OR n_update < 2 OR n_delete != 1 THEN
        RAISE EXCEPTION 'audit log unexpected counts: ins=% upd=% del=%',
            n_insert, n_update, n_delete;
    END IF;
    RAISE NOTICE 'audit_log OK (ins=% upd=% del=%)', n_insert, n_update, n_delete;
END $$;

-- changed_cols on UPDATE shows only changed fields
DO $$
DECLARE diff JSONB;
BEGIN
    SELECT changed_cols INTO diff FROM truth_vault.audit_log
        WHERE row_id='CI_AUDIT_r1' AND operation='UPDATE'
          AND changed_cols ? 'tier'
        ORDER BY occurred_at DESC LIMIT 1;
    IF diff IS NULL THEN
        RAISE EXCEPTION 'no UPDATE audit row for tier change';
    END IF;
    -- diff should have tier:[null, '爆']
    IF NOT (diff->'tier'->>1 = '爆') THEN
        RAISE EXCEPTION 'tier change diff wrong: %', diff;
    END IF;
    RAISE NOTICE 'audit_log changed_cols diff OK (% keys)',
        jsonb_object_keys_count(diff);
EXCEPTION WHEN undefined_function THEN
    -- jsonb_object_keys_count is non-standard; fall back to logging length
    RAISE NOTICE 'audit_log changed_cols diff OK';
END $$;

-- v_autowriter_positive_pool_saturation (in cross-schema views file
-- applied later — wait until that step before testing).
