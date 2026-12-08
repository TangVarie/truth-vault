-- truth_vault v1.40 · notes.audience_inferred_at 回填 (批 4 ⑩c, D-169 ⑦; 记录「D-B4」) —— owner 在 SQL editor 整份跑一次
--   (或 owner 点头之后由工程经 MCP 跑, 文件与 main 一字不差)
-- ════════════════════════════════════════════════════════════════════
-- 为什么: audience_inferred_at (notes_v1_2 就有的列) 从来没人写过, 生产 0 行有值; 它唯一的读者是看板视图
--   public.v_dash_overview.audience_tracked, 所以那个数一直是 0, 文档里于是写着「L3 受众层从没运行」。其实 essence 每次都写了
--   推断人群 (inferred_audience_profile), 只是没盖时间戳。批 4 起 annotate_essence_pass.write_essence_back 写人群画像时
--   同时写 audience_inferred_at, 和 essence_annotated_at 是同一个时刻; 人群画像是空的 ({}) 就写 NULL。这份文件补存量。
-- 12-01 生产只读 (跑之前, 只数数): notes 7,491 篇; inferred_audience_profile 非空 7,491 (都是 JSON 对象, 空对象 0);
--   其中 essence_annotated_at 为空 0; audience_inferred_at 有值 0。
-- 改什么: audience_inferred_at 为空、人群画像非空 (不是 NULL、也不是 {})、essence_annotated_at 不为空的篇, 填成它的
--   essence_annotated_at (那一次 essence 写人群画像的时刻)。只动这一列; 已经有值的 (代码合并之后 essence 写的) 不动;
--   人群画像是空的或 NULL 的不填 (「盖了戳 ⇔ 有非空的推断人群」); essence_annotated_at 为空的没法填, 留着, 回读里算 left_null。
-- 不改什么: 别的列一个不碰; 推断人群本身不重算; /console 这次不显示 audience_tracked (12-21 定)。
-- 前提: 代码 (write_essence_back 写 audience_inferred_at) 已经合并, 并且至少过了一晚 essence。早跑了也不坏事, 只是合并之前
--   那几晚新标的篇还是空的: verify #117 会数出来, 再跑一遍这份文件就补上。
-- 备份: 先把要填的篇记进 truth_vault.backup_notes_audience_inferred_at_20261208 (note_id、填之前的值 (都是 NULL)、
--   这份文件填进去的值、备份时间)。表开 RLS、收回 anon / authenticated 的权限 (verify #92b); 按 D-136 留着不删,
--   已登记在 docs/backup-registry.md (verify #92)。
-- 触发器和锁: 回填那一段在同一个事务里临时关掉 notes 上的审计触发器和 updated_at 触发器 (同 v1_23): 7.5k 行只写一个派生列,
--   不该往 audit_log 灌 7.5k 行, 也不该把每篇的 updated_at 都改成今天 (v_dash_system_pulse 的「最近更新」会跟着跳)。
--   代价: 这次填的值在 audit_log 里没有痕迹, 备份表和列注释就是记录。
--   事务一开头先拿 notes 的 SHARE ROW EXCLUSIVE 锁 (ALTER TABLE … DISABLE TRIGGER 本来就要这把锁): 拿到之后、COMMIT 之前,
--   别的会话写 notes (同步 upsert、essence 写回、写作台回填 lineage) 都得等; 读 notes 不受影响。整段只有几秒。
--   锁 5 秒拿不到 (有人正在写 notes) 就报错退出、整份回滚, 什么都没改, 换个时间再跑; 不会排在队里把后面的写都堵住。
--   中途出错也整份回滚, 触发器不会停在关着的状态。
-- 什么时候跑: 避开这三段 (都会写 notes): daily-sync (cron 02:17 UTC, GitHub 常拖到 07:30–09:30 UTC 才开跑, 连 essence 要
--   两三个小时)、features-sync (约 19:49–22:47 UTC)、写作台的 tv-sync (Railway cron 14:00 UTC, 往 notes 写 lineage)。
--   先在 Actions 页看一眼 daily-sync / features-sync 没在跑。
-- 可以重跑: 第二次跑时符合条件的篇已经填上了, 0 行变化, 备份表不多行; 有漏的 (合并前后那几晚标的) 第二次跑会补上并补进备份。
-- 回滚 (要的话): 只撤这份文件填进去、之后没被 essence 改过的值, 语句写在文件末尾 (注释掉的), 备份表的注释里也有同一句。
-- 跑完看最后那个 SELECT: inferred_nonempty ≈ 7.5k、stamped = inferred_nonempty、stamped_ne_essence 0、left_null 0、
--   backup_rows ≈ 7.5k (第一次跑; 之后不变, 除非补了漏的)。再看 verify_supabase_state.sql #117 = 0。
-- 夹具: scripts/check_audience_inferred_at_backfill_setup.sql + check_audience_inferred_at_backfill.sql (ci.yml sql job, 跑两遍)。
-- 在 notes_v1_2 之后应用。
-- ════════════════════════════════════════════════════════════════════

BEGIN;

SET LOCAL lock_timeout = '5s';
LOCK TABLE truth_vault.notes IN SHARE ROW EXCLUSIVE MODE;

-- ── 1. 备份表 ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS truth_vault.backup_notes_audience_inferred_at_20261208 (
    note_id              TEXT PRIMARY KEY,
    audience_inferred_at TIMESTAMP,            -- 填之前的值 (都是 NULL)
    filled_with          TIMESTAMP,            -- 这份文件填进去的值 (= 当时的 essence_annotated_at)
    backed_up_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE truth_vault.backup_notes_audience_inferred_at_20261208 ENABLE ROW LEVEL SECURITY;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON truth_vault.backup_notes_audience_inferred_at_20261208 FROM anon;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        REVOKE ALL ON truth_vault.backup_notes_audience_inferred_at_20261208 FROM authenticated;
    END IF;
END $$;
COMMENT ON TABLE truth_vault.backup_notes_audience_inferred_at_20261208 IS
  '批 4 ⑩c (D-169 ⑦) schemas/notes_v1_40_audience_inferred_at_backfill.sql 回填 notes.audience_inferred_at 之前, 被填的篇的原值 (都是 NULL) '
  '和填进去的值。回滚 (只撤这份文件填的、之后没被 essence 改过的): '
  'UPDATE truth_vault.notes n SET audience_inferred_at = b.audience_inferred_at FROM truth_vault.backup_notes_audience_inferred_at_20261208 b '
  'WHERE n.note_id = b.note_id AND n.audience_inferred_at IS NOT DISTINCT FROM b.filled_with; '
  '登记在 docs/backup-registry.md (D-136: 留着, 不删)。';

-- ── 2. 要填的篇 (拿到锁之后才取, 取完到 COMMIT 之间没人能改 notes) ──────────────
CREATE TEMP TABLE _v140 ON COMMIT DROP AS
SELECT note_id, essence_annotated_at AS fill
FROM truth_vault.notes
WHERE audience_inferred_at IS NULL
  AND essence_annotated_at IS NOT NULL
  AND inferred_audience_profile IS NOT NULL AND inferred_audience_profile <> '{}'::jsonb;

-- 已经备份过的 (回滚过、又要重填) 只更新「填进去的值」, 原值 (NULL) 留第一次的
INSERT INTO truth_vault.backup_notes_audience_inferred_at_20261208 (note_id, audience_inferred_at, filled_with)
SELECT v.note_id, NULL, v.fill FROM _v140 v
ON CONFLICT (note_id) DO UPDATE SET filled_with = EXCLUDED.filled_with
WHERE truth_vault.backup_notes_audience_inferred_at_20261208.filled_with IS DISTINCT FROM EXCLUDED.filled_with;

-- ── 3. 回填 (审计 / updated_at 触发器只在这一段关着) ───────────────────────
DO $fill$
BEGIN
    ALTER TABLE truth_vault.notes DISABLE TRIGGER tv_audit_notes;
    ALTER TABLE truth_vault.notes DISABLE TRIGGER tv_notes_updated_at;

    UPDATE truth_vault.notes n
       SET audience_inferred_at = v.fill
      FROM _v140 v
     WHERE n.note_id = v.note_id
       AND n.audience_inferred_at IS NULL;

    ALTER TABLE truth_vault.notes ENABLE TRIGGER tv_notes_updated_at;
    ALTER TABLE truth_vault.notes ENABLE TRIGGER tv_audit_notes;
END
$fill$;

-- ── 4. 列注释 ──────────────────────────────────────────────────────────
COMMENT ON COLUMN truth_vault.notes.audience_inferred_at IS
  'L3 推断人群的时刻: essence 写 inferred_audience_profile 的那一刻, 和 essence_annotated_at 同一个值 (annotate_essence_pass.write_essence_back, 批 4 ⑩c); '
  '人群画像是空的 ({}) 为 NULL。批 4 之前标的篇由 schemas/notes_v1_40_audience_inferred_at_backfill.sql 填成 essence_annotated_at '
  '(原值在 truth_vault.backup_notes_audience_inferred_at_20261208; 这一次没进 audit_log)。看板 v_dash_overview.audience_tracked 数它。';

COMMIT;

-- ── 5. 跑完看这一行 (只有计数) ──────────────────────────────────────────
SELECT count(*) FILTER (WHERE inferred_audience_profile IS NOT NULL AND inferred_audience_profile <> '{}'::jsonb) AS inferred_nonempty,
       count(*) FILTER (WHERE audience_inferred_at IS NOT NULL)                                                AS stamped,
       count(*) FILTER (WHERE audience_inferred_at IS NOT NULL
                          AND audience_inferred_at IS DISTINCT FROM essence_annotated_at)                      AS stamped_ne_essence,
       count(*) FILTER (WHERE inferred_audience_profile IS NOT NULL AND inferred_audience_profile <> '{}'::jsonb
                          AND audience_inferred_at IS NULL)                                                    AS left_null,
       (SELECT count(*) FROM truth_vault.backup_notes_audience_inferred_at_20261208)                           AS backup_rows
  FROM truth_vault.notes;

-- ── 回滚 (要的话再跑; 和备份表注释里那一句一字不差, check_audience_actual.py §5d 核着) ──────────────
-- UPDATE truth_vault.notes n SET audience_inferred_at = b.audience_inferred_at FROM truth_vault.backup_notes_audience_inferred_at_20261208 b WHERE n.note_id = b.note_id AND n.audience_inferred_at IS NOT DISTINCT FROM b.filled_with;
