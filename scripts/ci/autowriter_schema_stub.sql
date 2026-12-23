-- Mirror of sanshengliubu's actual schema/db/migrations/005_reference_samples_v2.sql.
-- Catches drift between truth-vault's sync write shape and what
-- ssll actually accepts. Bringing in the full column set here
-- means 001_add_source_tv_note_id.sql and build_reference_sample
-- both run against a faithful stub.
CREATE TABLE IF NOT EXISTS public.reference_samples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL DEFAULT '未命名样本',
    source_type TEXT DEFAULT 'screenshot',
    content_text TEXT,
    analysis JSONB,
    image_url TEXT,
    tags TEXT[] DEFAULT '{}',
    post_title TEXT,
    post_body TEXT,
    cover_image_b64 TEXT,
    top_comments JSONB DEFAULT '[]'::jsonb,
    platform TEXT,
    category TEXT,
    ai_analysis JSONB,
    quality_score INTEGER DEFAULT 0,
    created_by TEXT DEFAULT 'default',
    created_at TIMESTAMPTZ DEFAULT now()
);
-- All 5 autowriter tables in public, so migration 001 has
-- something to move into the autowriter schema. Production has
-- richer columns; this is a minimum viable footprint.
-- user_id / owner_id 列必须在 stub 里就有,
-- 否则后续 ALTER TABLE SET SCHEMA 搬过去之后, 002 的
-- "CREATE UNIQUE INDEX ON items (user_id, ...)" 会 ERROR
-- column "user_id" does not exist. 同理 006 的 backfill
-- 也读 projects.owner_id / batches.user_id (CI 暂时不跑
-- 006, 但放在 stub 里跟生产 schema 对齐, 防后续测试加进来时
-- 又踩同样的坑).
CREATE TABLE IF NOT EXISTS public.projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id UUID
);
CREATE TABLE IF NOT EXISTS public.batches (
    id UUID PRIMARY KEY, project_id UUID, user_id UUID, tactic TEXT
);
CREATE TABLE IF NOT EXISTS public.items (
    id UUID PRIMARY KEY, status TEXT, example_label TEXT, user_id UUID
);
CREATE TABLE IF NOT EXISTS public.versions (
    id UUID PRIMARY KEY, item_id UUID
);
CREATE TABLE IF NOT EXISTS public.memories (
    id UUID PRIMARY KEY
);
