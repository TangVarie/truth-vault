CREATE TABLE IF NOT EXISTS public.pipeline_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id TEXT,
    completed_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS public.outputs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID,
    version TEXT
);
-- ssll's own public.projects / stage_logs (autowriter's projects moved out above); RLS files need all 5
CREATE TABLE IF NOT EXISTS public.projects (id UUID PRIMARY KEY DEFAULT gen_random_uuid());
CREATE TABLE IF NOT EXISTS public.stage_logs (id UUID PRIMARY KEY DEFAULT gen_random_uuid(), run_id UUID);
-- autowriter.versions / autowriter.items already created by
-- migration 001 + 002. The minimum stub in earlier steps only
-- has (id, status, example_label) + (id, item_id) — but the
-- cross-schema views reference more columns (ai_engine on
-- versions for v_model_comparison; batch_id + created_at on
-- items for v_autowriter_positive_pool_saturation). Add via
-- ALTER ... IF NOT EXISTS so production schema (which has
-- these natively) is untouched.
ALTER TABLE autowriter.versions
    ADD COLUMN IF NOT EXISTS item_id UUID,
    ADD COLUMN IF NOT EXISTS ai_engine TEXT;
ALTER TABLE autowriter.items
    ADD COLUMN IF NOT EXISTS best_version_id UUID,
    ADD COLUMN IF NOT EXISTS batch_id UUID,
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();
