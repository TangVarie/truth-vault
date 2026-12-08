-- truth_vault v1.41 · 新表的飞书坐标存库, 不进仓库 (W-69, 2026-12-07)
-- ════════════════════════════════════════════════════════════════════
-- 为什么: 四个库都是公开的。11-23 交接定的规矩是表的 app_token 和带 token 的链接不进代码、文档、PR 和 Actions 日志。
--   老的 19 份 mapping 照旧把坐标写在 yaml 里 (已经在公开历史里, 不搬); 从这份起, 新表的 mapping 只写
--   sync_config.coords: db, 坐标放这张表。
-- 这份迁移全是加法: 一张表 truth_vault.feishu_sources, 一个项目一张飞书表一行。不改任何已有的表、视图、函数。
-- 谁读: 同步脚本和 preflight (scripts/_common.py resolve_feishu_tables), 用 service_role 只读; 日志里只打后 4 位。
-- 谁写: owner 在 Supabase SQL editor 填 (或 owner 点头后工程跑)。insert 语句放本地 SQL 文件, 不进任何仓库。
-- 权限: 开行级安全、不加策略; anon / authenticated 一概没有; service_role 只有 SELECT。文件末尾自己核一遍, 不对就报错停下。
-- 没跑这份 SQL 之前: 写了 coords: db 的项目在同步和 preflight 里打一行「库里还没有 truth_vault.feishu_sources」, 当作还没接入
--   跳过 (D-153); 老的 19 个项目不读这张表, 不受影响。所以先合代码还是先跑它都可以。
-- 怎么跑: 整份跑一次。可以重跑 (IF NOT EXISTS; 权限覆盖写; 不动已有的行)。
-- 填坐标 (示意, 尖括号换成真值; 只在本地 SQL 文件里写真值。只填 id 本身, 只有字母数字, 别贴整条链接: 否则同步报错 exit 2):
--   INSERT INTO truth_vault.feishu_sources (project_id, app_token, table_id, view_id, note)
--   VALUES ('<项目全名>', '<app_token>', '<table_id>', NULL, '<备注>')
--   ON CONFLICT (project_id, table_id) DO UPDATE
--     SET app_token = EXCLUDED.app_token, view_id = EXCLUDED.view_id, note = EXCLUDED.note;
-- 跑完核对 (只看后 4 位): SELECT project_id, count(*), string_agg(right(table_id, 4), ',') FROM truth_vault.feishu_sources GROUP BY 1;
-- 回滚: DROP TABLE truth_vault.feishu_sources;  (写了 coords: db 的项目随后按「还没接入」跳过)
-- ════════════════════════════════════════════════════════════════════
BEGIN;

CREATE TABLE IF NOT EXISTS truth_vault.feishu_sources (
    project_id TEXT NOT NULL,
    app_token  TEXT NOT NULL CHECK (btrim(app_token) <> ''),
    table_id   TEXT NOT NULL CHECK (btrim(table_id) <> ''),
    view_id    TEXT,
    note       TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, table_id)
);
ALTER TABLE truth_vault.feishu_sources ENABLE ROW LEVEL SECURITY;
-- truth_vault 的默认权限会给新表的 service_role 增删改 (notes_v1_2.sql): 这里收回, 只留读。
REVOKE ALL ON truth_vault.feishu_sources FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON truth_vault.feishu_sources TO service_role;
COMMENT ON TABLE truth_vault.feishu_sources IS
    '新表的飞书坐标 (W-69): mapping 写 sync_config.coords: db 的项目从这里取。owner 在 SQL editor 填; 脚本只读, 日志只打后 4 位。';

DO $$
DECLARE r TEXT;
BEGIN
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'truth_vault.feishu_sources'::regclass) THEN
        RAISE EXCEPTION 'truth_vault.feishu_sources 没开行级安全';
    END IF;
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF has_table_privilege(r, 'truth_vault.feishu_sources', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER') THEN
            RAISE EXCEPTION '% 对 truth_vault.feishu_sources 还有权限', r;
        END IF;
    END LOOP;
    IF NOT has_table_privilege('service_role', 'truth_vault.feishu_sources', 'SELECT')
       OR has_table_privilege('service_role', 'truth_vault.feishu_sources', 'INSERT, UPDATE, DELETE, TRUNCATE') THEN
        RAISE EXCEPTION 'service_role 对 truth_vault.feishu_sources 应该只有 SELECT';
    END IF;
END $$;

COMMIT;
