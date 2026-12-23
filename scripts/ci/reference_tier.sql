-- '参考' must be a legal tier now; pre-1.3 CHECK would reject this insert.
INSERT INTO truth_vault.projects (project_id, brand, product, category)
VALUES ('CI_REF', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier)
VALUES ('CI_REF_r1', 'CI_REF', 'content', '参考');
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_schema='truth_vault'
                     AND table_name='v_flywheel_sync_status'
                     AND column_name='total_reference') THEN
        RAISE EXCEPTION 'v_flywheel_sync_status missing total_reference (1.3 not applied?)';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.views
                   WHERE table_schema='truth_vault'
                     AND table_name='v_tier_discrepancy') THEN
        RAISE EXCEPTION 'v_tier_discrepancy view missing';
    END IF;
    RAISE NOTICE 'v1.3 reference tier + discrepancy view OK';
END $$;
-- clean up so later steps' row counts aren't polluted
DELETE FROM truth_vault.notes    WHERE note_id='CI_REF_r1';
DELETE FROM truth_vault.projects WHERE project_id='CI_REF';
