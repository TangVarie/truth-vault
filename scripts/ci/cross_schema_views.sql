DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.views
                   WHERE table_schema = 'truth_vault'
                   AND table_name = 'v_prompt_performance') THEN
        RAISE EXCEPTION 'v_prompt_performance view missing';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.views
                   WHERE table_schema = 'truth_vault'
                   AND table_name = 'v_model_comparison') THEN
        RAISE EXCEPTION 'v_model_comparison view missing';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.views
                   WHERE table_schema = 'truth_vault'
                   AND table_name = 'v_autowriter_positive_pool_saturation') THEN
        RAISE EXCEPTION 'v_autowriter_positive_pool_saturation view missing';
    END IF;
    RAISE NOTICE 'cross-schema views applied OK';
END $$;
-- Verify all three views are queryable (catches column drift)
SELECT COUNT(*) FROM truth_vault.v_prompt_performance;
SELECT COUNT(*) FROM truth_vault.v_model_comparison;
SELECT COUNT(*) FROM truth_vault.v_autowriter_positive_pool_saturation;

-- Seed saturation scenario: 5 TV-synced positive items in one
-- autowriter project, 3 of them share the same emotional_lever.
-- Expected: dominant_lever_ratio = 0.6 (3/5 dominant).
INSERT INTO truth_vault.projects (project_id, brand, product, category)
    VALUES ('CI_SAT', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier, emotional_lever) VALUES
    ('CI_SAT_n1', 'CI_SAT', 'c1', '爆', '焦虑撬动'),
    ('CI_SAT_n2', 'CI_SAT', 'c2', '爆', '焦虑撬动'),
    ('CI_SAT_n3', 'CI_SAT', 'c3', '爆', '焦虑撬动'),
    ('CI_SAT_n4', 'CI_SAT', 'c4', '爆', '造梦投射'),
    ('CI_SAT_n5', 'CI_SAT', 'c5', '爆', '共鸣释放');
INSERT INTO autowriter.batches (id, project_id) VALUES
    ('00000000-0000-0000-0000-000000c10001'::uuid,
     '00000000-0000-0000-0000-000000aaaa01'::uuid);
INSERT INTO autowriter.items
    (id, batch_id, example_label, external_source, external_source_id, created_at)
VALUES
    (gen_random_uuid(), '00000000-0000-0000-0000-000000c10001'::uuid,
     'positive', 'truth_vault', 'CI_SAT_n1', NOW() - INTERVAL '1 hour'),
    (gen_random_uuid(), '00000000-0000-0000-0000-000000c10001'::uuid,
     'positive', 'truth_vault', 'CI_SAT_n2', NOW() - INTERVAL '2 hour'),
    (gen_random_uuid(), '00000000-0000-0000-0000-000000c10001'::uuid,
     'positive', 'truth_vault', 'CI_SAT_n3', NOW() - INTERVAL '3 hour'),
    (gen_random_uuid(), '00000000-0000-0000-0000-000000c10001'::uuid,
     'positive', 'truth_vault', 'CI_SAT_n4', NOW() - INTERVAL '4 hour'),
    (gen_random_uuid(), '00000000-0000-0000-0000-000000c10001'::uuid,
     'positive', 'truth_vault', 'CI_SAT_n5', NOW() - INTERVAL '5 hour');
DO $$
DECLARE r RECORD;
BEGIN
    SELECT * INTO r FROM truth_vault.v_autowriter_positive_pool_saturation
        WHERE aw_project_id = '00000000-0000-0000-0000-000000aaaa01'::uuid;
    IF r.active_positive_count != 5 THEN
        RAISE EXCEPTION 'expected 5 active positives, got %', r.active_positive_count;
    END IF;
    IF r.distinct_lever_count != 3 THEN
        RAISE EXCEPTION 'expected 3 distinct levers, got %', r.distinct_lever_count;
    END IF;
    IF r.top_lever_count != 3 THEN
        RAISE EXCEPTION 'expected top_lever_count=3 (焦虑撬动 x3), got %', r.top_lever_count;
    END IF;
    IF ABS(r.dominant_lever_ratio - 0.60) > 0.01 THEN
        RAISE EXCEPTION 'expected dominant_lever_ratio=0.60, got %', r.dominant_lever_ratio;
    END IF;
    RAISE NOTICE 'v_autowriter_positive_pool_saturation OK (active=5, distinct=3, top=3, ratio=%)',
        r.dominant_lever_ratio;
END $$;
