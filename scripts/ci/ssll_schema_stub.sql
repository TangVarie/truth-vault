INSERT INTO public.reference_samples (
    id, title, source_type, content_text, post_title, post_body,
    top_comments, platform, category, ai_analysis,
    quality_score, tags, source_truth_vault_note_id, created_at
) VALUES (
    gen_random_uuid(),
    -- Mirrors build_reference_sample post-2026-05-21 audit fix:
    -- source_type='pack' (sanshengliubu reads `.eq("source_type","pack")`)
    -- platform='小红书' (sanshengliubu UI/retrieval uses 中文)
    'TV smoke title', 'pack', 'TV smoke body',
    'TV smoke title', 'TV smoke body',
    '[{"text":"评论1","role":"素人","pinned":false},
      {"text":"评论2","role":"贴主","pinned":true}]'::jsonb,
    '小红书', '保健品',
    '{"_truth_vault_note_id":"NUC_phase1_rec1",
      "_truth_vault_tier":"爆",
      "_truth_vault_brand":"NUC"}'::jsonb,
    100, ARRAY['truth_vault_sync','爆']::TEXT[],
    'NUC_phase1_rec1', NOW()
);
DO $$
DECLARE n INT; pt TEXT;
BEGIN
    SELECT COUNT(*), MAX(post_title) INTO n, pt
    FROM public.reference_samples
    WHERE source_truth_vault_note_id = 'NUC_phase1_rec1';
    IF n != 1 OR pt != 'TV smoke title' THEN
        RAISE EXCEPTION 'TV → ssll smoke INSERT failed: rows=% post_title=%', n, pt;
    END IF;
    RAISE NOTICE 'TV → ssll smoke INSERT OK (rows=%)', n;
END $$;
-- Idempotency: re-inserting with the same source_truth_vault_note_id
-- now violates a partial UNIQUE index (2026-05-22 audit P1-3 fix).
-- Application layer still pre-checks via existing_ssll_sample_id()
-- to skip the round-trip, but DB-level UNIQUE is the actual
-- correctness guarantee under concurrency. Confirm the index
-- exists AND is unique (the old patch 001 created it as a plain
-- INDEX which would silently allow duplicates).
DO $$
DECLARE
    is_unique BOOLEAN;
BEGIN
    SELECT i.indisunique INTO is_unique
    FROM pg_index i
    JOIN pg_class c ON c.oid = i.indexrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relname IN ('idx_reference_samples_tv_note',
                        'idx_reference_samples_tv_note_id_unique');
    IF is_unique IS NULL THEN
        RAISE EXCEPTION 'reference_samples tv_note index missing — '
                        'sanshengliubu-patches/001 not applied';
    END IF;
    IF NOT is_unique THEN
        RAISE EXCEPTION 'reference_samples tv_note index exists but '
                        'indisunique=false — apply '
                        'sanshengliubu-patches/003_strengthen_tv_note_id_unique.sql';
    END IF;
    RAISE NOTICE 'reference_samples tv_note partial UNIQUE present';
END $$;

-- Concurrency smoke test: a second INSERT with the same
-- source_truth_vault_note_id must raise SQLSTATE 23505.
-- NOTE: public.reference_samples.id is UUID (not TEXT) in the
-- ssll v2 schema — gen_random_uuid() goes in directly, no ::TEXT cast.
DO $$
BEGIN
    BEGIN
        INSERT INTO public.reference_samples (
            id, title, source_type, content_text, post_title,
            post_body, top_comments, platform, category, ai_analysis,
            quality_score, tags, source_truth_vault_note_id, created_at
        ) VALUES (
            gen_random_uuid(),
            'TV smoke title (dup)', 'pack', '正文', 'TV smoke title (dup)',
            '正文', '[]'::jsonb, '小红书', NULL,
            '{"_truth_vault_note_id":"NUC_phase1_rec1"}'::jsonb,
            100, ARRAY['truth_vault_sync','爆']::TEXT[],
            'NUC_phase1_rec1', NOW()
        );
        RAISE EXCEPTION 'TV → ssll concurrency smoke FAIL: duplicate INSERT was accepted';
    EXCEPTION WHEN unique_violation THEN
        RAISE NOTICE 'TV → ssll concurrency smoke OK: duplicate INSERT rejected with 23505';
    END;
END $$;
