-- check_dash_pulse_v7_setup.sql —— schemas/dashboard_views_v7_pulse_desk.sql 的 CI 夹具前半 (批 4 ⑥; D-170 工程第 8 条 / AU-S7b)。
-- ci.yml sql job 一条 psql 连着跑, 同一个会话:
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_dash_pulse_v7_setup.sql -f schemas/dashboard_views_v7_pulse_desk.sql
--        -f schemas/dashboard_views_v7_pulse_desk.sql -f scripts/check_dash_pulse_v7.sql
-- 这一半在 v7 之前做三件事:
--   1. CI 库里没有 aw 的 tv_note_links: 照 aw 迁移 009 / 020 建一张只有 v7 要读的三列的空表 (生产上那张是 aw 的, 不在这里建)。
--   2. 把 v7 跑之前 (v5 那个) 视图的 oid 记进临时表 pulse_oid: 后半核 v7 是 CREATE OR REPLACE、oid 没变 (不是 DROP + CREATE)。
--   3. 照 Supabase 建库时的样子, 让 public 下新建的表 / 视图默认给 anon / authenticated 全部权限
--      (同 check_verify_rows_pg.py 的 DEFAULT_GRANT): v7 要是 DROP + CREATE, 新视图会带上 anon 的 INSERT, 后半 (g) 红。
--      后半一开头 (事务外) 就把这条默认授权撤掉, 后面的步骤不受影响。
\set ON_ERROR_STOP on
DO $$
BEGIN
    IF NOT (current_database() LIKE 'tv\_ci%' OR current_database() IN ('tv_repair', 'tv_full_ci')) THEN
        RAISE EXCEPTION '看板脉搏 v7 夹具只在一次性的 CI 库上跑, 现在连的是 %: 停, 什么都没改', current_database();
    END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS autowriter;
CREATE TABLE IF NOT EXISTS autowriter.tv_note_links (
    note_id    TEXT PRIMARY KEY,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),   -- aw 迁移 009
    gate_at    TIMESTAMPTZ                            -- aw 迁移 020 (可空)
);

DROP TABLE IF EXISTS pg_temp.pulse_oid;
CREATE TEMP TABLE pulse_oid AS SELECT 'public.v_dash_system_pulse'::regclass::oid AS oid;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO anon, authenticated;
    END IF;
END $$;
