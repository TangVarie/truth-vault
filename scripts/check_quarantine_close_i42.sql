-- check_quarantine_close_i42.sql · owner SQL v1_39 (I-42 ②, 隔离区陈年「待处理」关掉) 的夹具测试。CI 的 sql job 在 v1_36 那一步之后跑一行:
--   psql -v ON_ERROR_STOP=1 -q -f scripts/check_quarantine_close_i42_setup.sql -f schemas/notes_v1_39_quarantine_close_i42.sql \
--        -f scripts/check_quarantine_close_i42.sql
-- setup 铺夹具 (139 行要关的 + 一圈诱饵, 时区设成北京、默认授权放最宽), 中间的 -f 是 owner SQL 的第一遍;
-- 本文件核第一遍, 用 \i 再跑两遍 (重跑 / 回滚之后再关), 另起一个 psql 再跑两遍 (S4 / S6 该停的那两回, 要收回报错核是哪一道停的),
-- 最后删掉夹具的行。备份表留着 (下一次跑 setup 开头删):
--   ci.yml 下一步 check_verify_rows_pg.py 的底数 #92 = 0 / #92b = 0 连它一起核 —— 表名改了、登记册和 #92 没跟上就红。
-- 单独跑本文件会红 (没有夹具)。路径按仓库根目录写 (同 check_owner_sql_b2.sql); 另起的 psql 照本会话的 HOST / PORT / USER / DBNAME 连,
-- 密码走环境变量 PGPASSWORD (CI sql job 有)。
--
--   S1 第一遍: 139 行都是 resolved + 'owner (via I-42)' + 那句固定的话, reviewed_at 是跑的时刻的 UTC (会话在北京时间也一样);
--      备份 139 行, 存的是改之前的 (pending、三个审阅列都空), 项目 / 记录 / reason / 隔离时刻和原来一样
--   S2 诱饵一个没动: 同记录的 missing_required 行、早先关过的、I-03 关过的、人认领过的、列不对的、12-01 才隔离的、
--      reason 写法不对的、别的项目的、多一列的, 还有 CI 早先步骤留下的 CI_OK 行 —— 整张表除那 139 行外和跑之前一字不差
--   S3 第二遍 (\i): 整张隔离表和备份表一行没变 (reviewed_at、backed_up_at 都和第一遍一样)
--   S4 跑过之后又多出一行同样条件的 pending (ANSHEN): owner SQL 在另一个 psql 里跑 (ON_ERROR_STOP 开着, 出错就断开 =
--      整份回滚, 同 SQL editor), 收回它的报错 → 停在 2 节第二道 (「本文件关过的 69 行、还待处理的 1 行」, 改了一半那条路);
--      那一行还是 pending、备份还是 139 行、139 行没变; 然后删掉那一行
--   S5 照表注释回滚: 先模拟之后别人改过 139 行里的 3 行 —— t001 认领 (rejected, 'owner (via D-053)')、t002 别的一次清扫关的
--      (还是 resolved, 标记是别的, I-03 那样)、a001 只把 status 改成 reviewed (标记还是 'owner (via I-42)');
--      再跑注释里「-- >>> i42 undo」和「-- <<< i42 undo」之间那一句 → 136 行回到 pending、三个审阅列空, 那 3 行一个不动
--      (t002 只有标记条件挡得住, a001 只有 status 条件挡得住); 文件末尾注释掉的那一份和表注释里的一字不差
--   S6 回滚之后: 两个项目都是「一行都没关过」(第一次跑的样子), 可那 3 行被别人改过、待处理的只剩 68 / 68 → 另一个 psql 里
--      再跑, 停在 2 节第一道 (「ANSHEN_phase1 待处理的有 68 行 (期望 69): 库变了」, 第一次跑之前库就变了那条路), 什么都没改;
--      那 3 行撤回 pending 之后 \i → 139 行又是 resolved; 备份没被覆盖 (还是第一遍的值和 backed_up_at)
--   S7 备份表开了 RLS, 默认授权下 anon / authenticated 一样权限都没有, 注释里有回滚的两个记号
-- 反证 (12-01 实跑 22 条, 都按预期):
--   备份挪到 UPDATE 之后 → S1 (备份存成 resolved); reviewed_at 不写 AT TIME ZONE 'UTC' → S1;
--   去掉列名条件 / 日期条件 / reason 不按项目配对 / 只按 reason 不按项目 → 第一遍就停 (待处理的数不对);
--   按记录号改 (改到同记录的 missing_required 行) → 第一遍就停 (回读 twins 变了); UPDATE 不限 todo / pending → S3;
--   备份 ON CONFLICT DO UPDATE → S6 (backed_up_at 变了); 去掉 2 节整个检查 → S4 (停在 5 节回读, 不是 2 节那句话);
--   只去掉 2 节第一道 (库变了) → S6 (停在第二道, 话不对); 只去掉 2 节第二道 (改了一半) → S4 (停在 5 节回读);
--   2 节的检查和 5 节的回读都去掉 → S4 (没报错);
--   回滚去掉标记条件 → S5 (t002 被还原); 回滚去掉 status 条件 → S5 (a001 被还原); 两个条件都去掉 → S5 (3 行都被还原);
--   文件末尾那一份和表注释不一样 → S5;
--   去掉 REVOKE → S7 (下一步 #92b 也红); #92 VALUES 和登记册都去掉这一条 → 下一步 #92 = 1;
--   只去掉登记册那一行 → check_verify_backup_registry.py; README Step 0 没这一条、sql job 没有 -f schemas/notes_v1_39… → check_schema_deploy_list.py。

\set QUIET on
\set ON_ERROR_STOP 1

ALTER DEFAULT PRIVILEGES IN SCHEMA truth_vault REVOKE SELECT, INSERT ON TABLES FROM anon, authenticated;

-- ═══ S1 第一遍 ═══════════════════════════════════════════════════════════
DO $$
DECLARE n bigint; t0 timestamp; bad bigint;
BEGIN
    SELECT t.t0 INTO t0 FROM cii42_t0 t;
    SELECT count(*) INTO n FROM truth_vault.undeclared_fields_quarantine q JOIN cii42_target t USING (quarantine_id)
    WHERE q.status = 'resolved' AND q.reviewed_by = 'owner (via I-42)'
      AND q.review_decision = 'I-42 ②: 2026-09 未声明列「下次巡查时间」让整行进了隔离的陈年行。D-055 (09-11) 起未声明列只收进 raw_extra、不再整行隔离, '
                              '这个原因不会再写; 同一记录当时缺正文的那件事由它的 missing_required:raw_content 行照旧管 (本次不碰)';
    IF n <> 139 THEN
        RAISE EXCEPTION 'S1 第一遍应关 139 行 (resolved + owner (via I-42) + 固定的那句话), 实际 %', n;
    END IF;
    SELECT count(*) INTO bad FROM truth_vault.undeclared_fields_quarantine q JOIN cii42_target t USING (quarantine_id)
    WHERE q.reviewed_at IS NULL OR q.reviewed_at < t0 OR q.reviewed_at > (clock_timestamp() AT TIME ZONE 'UTC') + interval '1 second';
    IF bad > 0 OR (SELECT count(DISTINCT reviewed_at) FROM truth_vault.undeclared_fields_quarantine
                   WHERE quarantine_id IN (SELECT quarantine_id FROM cii42_target)) <> 1 THEN
        RAISE EXCEPTION 'S1 reviewed_at 应是跑的那一刻的 UTC (会话是北京时间), 一个值; 有 % 行不对', bad;
    END IF;
    IF (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208) <> 139 THEN
        RAISE EXCEPTION 'S1 备份应 139 行, 实际 %', (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208);
    END IF;
    SELECT count(*) INTO bad
    FROM truth_vault.backup_quarantine_i42_20261208 b
    LEFT JOIN cii42_before o USING (quarantine_id)
    WHERE o.quarantine_id IS NULL OR b.quarantine_id NOT IN (SELECT quarantine_id FROM cii42_target)
       OR b.status IS DISTINCT FROM 'pending' OR b.review_decision IS NOT NULL OR b.reviewed_by IS NOT NULL OR b.reviewed_at IS NOT NULL
       OR (b.project_id, b.feishu_record_id, b.reason, b.quarantined_at) IS DISTINCT FROM (o.project_id, o.feishu_record_id, o.reason, o.quarantined_at)
       OR b.backed_up_at IS NULL;
    IF bad > 0 THEN
        RAISE EXCEPTION 'S1 备份有 % 行不是改之前的原样 (应是那 139 行、pending、三个审阅列空)', bad;
    END IF;
    RAISE NOTICE '✓ S1 第一遍: 139 行关成 resolved + owner (via I-42), reviewed_at 按 UTC; 备份 139 行是改之前的原样';
END $$;

-- ═══ S2 诱饵一个没动 (整张表除那 139 行外和跑之前一字不差) ═════════════════════════
CREATE TEMP TABLE cii42_now AS
SELECT quarantine_id, project_id, feishu_record_id, reason, status, review_decision, reviewed_by, reviewed_at, quarantined_at,
       undeclared_field_names, raw_row
FROM truth_vault.undeclared_fields_quarantine
WHERE quarantine_id NOT IN (SELECT quarantine_id FROM cii42_target);
DO $$
DECLARE d bigint;
BEGIN
    SELECT count(*) INTO d FROM (
        (SELECT * FROM cii42_before WHERE quarantine_id NOT IN (SELECT quarantine_id FROM cii42_target) EXCEPT ALL SELECT * FROM cii42_now)
        UNION ALL
        (SELECT * FROM cii42_now EXCEPT ALL SELECT * FROM cii42_before WHERE quarantine_id NOT IN (SELECT quarantine_id FROM cii42_target))) x;
    IF d > 0 THEN
        RAISE EXCEPTION 'S2 那 139 行以外有 % 行变了 (诱饵或 CI 早先的行被动了)', d;
    END IF;
    IF (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine
        WHERE reason = 'missing_required:raw_content' AND status = 'pending' AND feishu_record_id ~ '^CII42_[at][0-9]{3}$') <> 139 THEN
        RAISE EXCEPTION 'S2 同记录的 missing_required 行应还是 139 行 pending';
    END IF;
    IF (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine WHERE reviewed_by = 'owner (via I-42)') <> 139 THEN
        RAISE EXCEPTION 'S2 带 owner (via I-42) 标记的应正好 139 行';
    END IF;
    RAISE NOTICE '✓ S2 诱饵 (同记录的 missing_required、早先关过的、I-03 关过的、认领过的、列不对的、12-01 才隔离的、reason 写法不对的、别的项目的、多一列的) 和 CI_OK 行一个没动';
END $$;

-- ═══ S3 第二遍: 整张隔离表和备份表一行没变 ═══════════════════════════════════
CREATE TEMP TABLE cii42_snap1 AS SELECT * FROM truth_vault.undeclared_fields_quarantine;
CREATE TEMP TABLE cii42_bsnap1 AS SELECT * FROM truth_vault.backup_quarantine_i42_20261208;
\i schemas/notes_v1_39_quarantine_close_i42.sql
DO $$
DECLARE d bigint; db bigint;
BEGIN
    SELECT count(*) INTO d FROM (
        (SELECT * FROM cii42_snap1 EXCEPT ALL SELECT * FROM truth_vault.undeclared_fields_quarantine)
        UNION ALL (SELECT * FROM truth_vault.undeclared_fields_quarantine EXCEPT ALL SELECT * FROM cii42_snap1)) x;
    SELECT count(*) INTO db FROM (
        (SELECT * FROM cii42_bsnap1 EXCEPT ALL SELECT * FROM truth_vault.backup_quarantine_i42_20261208)
        UNION ALL (SELECT * FROM truth_vault.backup_quarantine_i42_20261208 EXCEPT ALL SELECT * FROM cii42_bsnap1)) x;
    IF d > 0 OR db > 0 THEN
        RAISE EXCEPTION 'S3 第二遍不该改任何东西: 隔离表 % 行、备份表 % 行变了 (reviewed_at / backed_up_at 被刷新?)', d, db;
    END IF;
    RAISE NOTICE '✓ S3 第二遍 0 行变化 (隔离表、备份表都和第一遍之后一样)';
END $$;

-- ═══ S4 跑过之后又多出一行同样条件的 pending → 停在 2 节第二道 (改了一半那条路)、整份回滚 ═══════════════
-- owner SQL 在另一个 psql 里跑 (ON_ERROR_STOP 开着: 出错就断开、整份回滚, 同 SQL editor), 它的报错收回来核是哪一道停的
-- (同一个会话里关掉 ON_ERROR_STOP 跑的话, RAISE 之后那几句的 25P02 会盖掉 RAISE 本身的报错, 看不出是哪一道)。
INSERT INTO truth_vault.undeclared_fields_quarantine
    (project_id, feishu_record_id, raw_row, undeclared_field_names, reason, status, quarantined_at)
VALUES ('ANSHEN_phase1', 'CII42_x001', '{}', ARRAY['下次巡查时间'], 'undeclared_fields:下次巡查时间', 'pending', '2026-09-10 04:00');
\set cii42_run `psql -X -w -q -v ON_ERROR_STOP=1 -h :'HOST' -p :'PORT' -U :'USER' -d :'DBNAME' -f schemas/notes_v1_39_quarantine_close_i42.sql 2>&1 >/dev/null; echo "rc=$?"`
CREATE TEMP TABLE cii42_err AS SELECT :'cii42_run'::text AS out;
DO $$
DECLARE d bigint; o text := (SELECT e.out FROM cii42_err e);
BEGIN
    IF o !~ 'rc=[1-9][0-9]*$' THEN
        RAISE EXCEPTION 'S4 多了一行同样条件的 pending, owner SQL 应报错停下, 可它没报错 (输出: %)', o;
    END IF;
    IF strpos(o, 'v1_39: ANSHEN_phase1 本文件关过的 69 行、还待处理的 1 行') = 0 THEN
        RAISE EXCEPTION 'S4 应停在 2 节第二道 (本文件关过的 69 行、还待处理的 1 行: 改了一半 / 跑过之后又多出几行), 实际输出: %', o;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM truth_vault.undeclared_fields_quarantine
                   WHERE feishu_record_id = 'CII42_x001' AND status = 'pending' AND reviewed_by IS NULL AND reviewed_at IS NULL) THEN
        RAISE EXCEPTION 'S4 多出来的那一行被关了 (应停下、整份回滚)';
    END IF;
    SELECT count(*) INTO d FROM (
        (SELECT * FROM cii42_snap1 EXCEPT ALL SELECT * FROM truth_vault.undeclared_fields_quarantine)
        UNION ALL (SELECT * FROM truth_vault.undeclared_fields_quarantine WHERE feishu_record_id IS DISTINCT FROM 'CII42_x001'
                   EXCEPT ALL SELECT * FROM cii42_snap1)) x;
    IF d > 0 OR (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208) <> 139 THEN
        RAISE EXCEPTION 'S4 停下之后应什么都没改: 隔离表 % 行变了, 备份 % 行 (应 139)', d,
            (SELECT count(*) FROM truth_vault.backup_quarantine_i42_20261208);
    END IF;
    RAISE NOTICE '✓ S4 跑过之后又多出一行 → 停在 2 节第二道 (改了一半), 整份回滚, 什么都没改';
END $$;
DELETE FROM truth_vault.undeclared_fields_quarantine WHERE feishu_record_id = 'CII42_x001';

-- ═══ S5 照表注释回滚 ═════════════════════════════════════════════════════
-- 文件末尾注释掉的那一份 (最后一对记号之间, 去掉 "-- ") 和表注释里那一份要一字不差 (COMMENT 字面量里那一对记号也在行首, 所以取最后一对)。
\set cii42_file_undo `awk '/^-- >>> i42 undo$/ {b = ""; f = 1; next} /^-- <<< i42 undo$/ {f = 0; last = b; next} f {b = b substr($0, 4) "\n"} END {printf "%s", last}' schemas/notes_v1_39_quarantine_close_i42.sql`
CREATE TEMP TABLE cii42_file_undo AS SELECT :'cii42_file_undo'::text AS s;
-- 之后别人又改过 139 行里的 3 行 (模拟): 回滚只认「resolved + owner (via I-42)」, 这 3 行都不该被还原
--   CII42_t001 人认领了 (rejected, 'owner (via D-053)'): status 条件、标记条件都挡得住
--   CII42_t002 之后别的一次清扫关的 (还是 resolved, 标记换成别的, I-03 那样): 只有标记条件挡得住
--   CII42_a001 只把 status 改成 reviewed (标记还是 'owner (via I-42)'): 只有 status 条件挡得住
UPDATE truth_vault.undeclared_fields_quarantine SET status = 'rejected', reviewed_by = 'owner (via D-053)',
       review_decision = 'CI 模拟之后有人认领', reviewed_at = '2026-12-20 01:00'
WHERE feishu_record_id = 'CII42_t001' AND reason = 'undeclared_fields';
UPDATE truth_vault.undeclared_fields_quarantine SET reviewed_by = 'CI I-03 marker',
       review_decision = 'CI 模拟之后别的一次清扫关的', reviewed_at = '2026-12-21 01:00'
WHERE feishu_record_id = 'CII42_t002' AND reason = 'undeclared_fields';
UPDATE truth_vault.undeclared_fields_quarantine SET status = 'reviewed'
WHERE feishu_record_id = 'CII42_a001' AND reason = 'undeclared_fields:下次巡查时间';
CREATE TEMP TABLE cii42_later AS
SELECT * FROM truth_vault.undeclared_fields_quarantine
WHERE (feishu_record_id, reason) IN (('CII42_t001', 'undeclared_fields'), ('CII42_t002', 'undeclared_fields'),
                                     ('CII42_a001', 'undeclared_fields:下次巡查时间'));
DO $$
DECLARE c text; s text;
BEGIN
    -- 夹具自己先核: 3 行确实是上面那 3 种样子 (不然这一段就考空了)
    IF (SELECT count(*) FROM cii42_later) <> 3
       OR NOT EXISTS (SELECT 1 FROM cii42_later WHERE feishu_record_id = 'CII42_t001' AND status = 'rejected' AND reviewed_by <> 'owner (via I-42)')
       OR NOT EXISTS (SELECT 1 FROM cii42_later WHERE feishu_record_id = 'CII42_t002' AND status = 'resolved' AND reviewed_by <> 'owner (via I-42)')
       OR NOT EXISTS (SELECT 1 FROM cii42_later WHERE feishu_record_id = 'CII42_a001' AND status <> 'resolved' AND reviewed_by = 'owner (via I-42)') THEN
        RAISE EXCEPTION 'S5 夹具: 之后别人改过的 3 行没铺对 (t001 rejected / t002 resolved + 别的标记 / a001 reviewed + 本文件的标记)';
    END IF;
    c := obj_description('truth_vault.backup_quarantine_i42_20261208'::regclass, 'pg_class');
    s := substring(c FROM E'-- >>> i42 undo\n(.*)\n-- <<< i42 undo');
    IF s IS NULL OR s !~ '^UPDATE truth_vault\.undeclared_fields_quarantine ' THEN
        RAISE EXCEPTION 'S5 备份表注释里找不到「-- >>> i42 undo」…「-- <<< i42 undo」之间的回滚语句';
    END IF;
    IF s IS DISTINCT FROM (SELECT f.s FROM cii42_file_undo f) THEN
        RAISE EXCEPTION 'S5 文件末尾注释掉的回滚和表注释里的不一样 (注释: % / 文件: %)', s, (SELECT f.s FROM cii42_file_undo f);
    END IF;
    EXECUTE rtrim(s, '; ');
END $$;
DO $$
DECLARE n bigint; moved text;
BEGIN
    SELECT string_agg(l.feishu_record_id, ', ' ORDER BY l.feishu_record_id) INTO moved
    FROM cii42_later l JOIN truth_vault.undeclared_fields_quarantine q USING (quarantine_id)
    WHERE (q.status, q.review_decision, q.reviewed_by, q.reviewed_at) IS DISTINCT FROM (l.status, l.review_decision, l.reviewed_by, l.reviewed_at);
    IF moved IS NOT NULL THEN
        RAISE EXCEPTION 'S5 之后别人改过的行被回滚动了: % (回滚只该还原 resolved + owner (via I-42) 的行; t001 认领、t002 别的标记关的、a001 只改了 status)', moved;
    END IF;
    SELECT count(*) INTO n FROM truth_vault.undeclared_fields_quarantine q JOIN cii42_target t USING (quarantine_id)
    WHERE q.status = 'pending' AND q.review_decision IS NULL AND q.reviewed_by IS NULL AND q.reviewed_at IS NULL;
    IF n <> 136 THEN
        RAISE EXCEPTION 'S5 回滚之后应 136 行回到 pending、三个审阅列空, 实际 %', n;
    END IF;
    IF EXISTS (SELECT 1 FROM truth_vault.undeclared_fields_quarantine WHERE status = 'resolved' AND reviewed_by = 'owner (via I-42)') THEN
        RAISE EXCEPTION 'S5 回滚之后不该还有 resolved + owner (via I-42) 的行';
    END IF;
    RAISE NOTICE '✓ S5 照表注释回滚: 136 行回到原样, 之后别人改过的 3 行 (认领的、别的标记关的、只改了 status 的) 不动; 文件末尾那一份和注释一字不差';
END $$;

-- ═══ S6 回滚之后: 库变了就先停 (第一次跑那条路); 撤回之后再关 ════════════════════════════
-- 回滚之后两个项目都是「本文件一行都没关过」, 就是第一次跑的样子; 可 S5 那 3 行被别人改过, 待处理的只剩 ANSHEN 68 / TUGE 68 ——
-- 正是第一次跑之前库就变了: 要停在 2 节第一道 (库变了), 什么都不改。同 S4 在另一个 psql 里跑、收回报错。
CREATE TEMP TABLE cii42_snap2 AS SELECT * FROM truth_vault.undeclared_fields_quarantine;
\set cii42_run `psql -X -w -q -v ON_ERROR_STOP=1 -h :'HOST' -p :'PORT' -U :'USER' -d :'DBNAME' -f schemas/notes_v1_39_quarantine_close_i42.sql 2>&1 >/dev/null; echo "rc=$?"`
CREATE TEMP TABLE cii42_drift AS SELECT :'cii42_run'::text AS out;
DO $$
DECLARE d bigint; db bigint; o text := (SELECT e.out FROM cii42_drift e);
BEGIN
    IF o !~ 'rc=[1-9][0-9]*$' THEN
        RAISE EXCEPTION 'S6 回滚之后待处理的只剩 68 / 68 (库变了), owner SQL 应报错停下, 可它没报错 (输出: %)', o;
    END IF;
    IF strpos(o, 'v1_39: ANSHEN_phase1 待处理的有 68 行 (期望 69): 库变了') = 0 THEN
        RAISE EXCEPTION 'S6 应停在 2 节第一道 (ANSHEN_phase1 待处理的有 68 行 (期望 69): 库变了), 实际输出: %', o;
    END IF;
    SELECT count(*) INTO d FROM (
        (SELECT * FROM cii42_snap2 EXCEPT ALL SELECT * FROM truth_vault.undeclared_fields_quarantine)
        UNION ALL (SELECT * FROM truth_vault.undeclared_fields_quarantine EXCEPT ALL SELECT * FROM cii42_snap2)) x;
    SELECT count(*) INTO db FROM (
        (SELECT * FROM cii42_bsnap1 EXCEPT ALL SELECT * FROM truth_vault.backup_quarantine_i42_20261208)
        UNION ALL (SELECT * FROM truth_vault.backup_quarantine_i42_20261208 EXCEPT ALL SELECT * FROM cii42_bsnap1)) x;
    IF d > 0 OR db > 0 THEN
        RAISE EXCEPTION 'S6 库变了停下之后应什么都没改: 隔离表 % 行、备份表 % 行变了', d, db;
    END IF;
    RAISE NOTICE '✓ S6 回滚之后库变了 (68 / 68) → 停在 2 节第一道 (库变了), 什么都没改';
END $$;
-- 那 3 行撤回 (回到 pending、三个审阅列空), 再跑: 139 行又关上; 备份不被覆盖
UPDATE truth_vault.undeclared_fields_quarantine SET status = 'pending', reviewed_by = NULL, review_decision = NULL, reviewed_at = NULL
WHERE quarantine_id IN (SELECT quarantine_id FROM cii42_later);
\i schemas/notes_v1_39_quarantine_close_i42.sql
DO $$
DECLARE db bigint;
BEGIN
    IF (SELECT count(*) FROM truth_vault.undeclared_fields_quarantine q JOIN cii42_target t USING (quarantine_id)
        WHERE q.status = 'resolved' AND q.reviewed_by = 'owner (via I-42)') <> 139 THEN
        RAISE EXCEPTION 'S6 回滚之后再跑应又关上 139 行';
    END IF;
    SELECT count(*) INTO db FROM (
        (SELECT * FROM cii42_bsnap1 EXCEPT ALL SELECT * FROM truth_vault.backup_quarantine_i42_20261208)
        UNION ALL (SELECT * FROM truth_vault.backup_quarantine_i42_20261208 EXCEPT ALL SELECT * FROM cii42_bsnap1)) x;
    IF db > 0 THEN
        RAISE EXCEPTION 'S6 再关一遍不该覆盖第一次的备份 (% 行变了, 原值或 backed_up_at)', db;
    END IF;
    RAISE NOTICE '✓ S6 回滚之后: 库变了先停; 撤回之后再跑 139 行又关上, 备份还是第一遍的原值';
END $$;

-- ═══ S7 备份表的权限和注释 ════════════════════════════════════════════════
DO $$
DECLARE t text := 'truth_vault.backup_quarantine_i42_20261208'; c text;
BEGIN
    IF has_table_privilege('anon', t, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER')
       OR has_table_privilege('authenticated', t, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER') THEN
        RAISE EXCEPTION 'S7 默认授权下 % 还给 anon / authenticated 留着权限 (REVOKE 没起作用)', t;
    END IF;
    IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = t::regclass) THEN
        RAISE EXCEPTION 'S7 % 没开 RLS', t;
    END IF;
    c := obj_description(t::regclass, 'pg_class');
    IF strpos(c, E'\n-- >>> i42 undo\n') = 0 OR strpos(c, E'\n-- <<< i42 undo\n') = 0 OR strpos(c, '回滚') = 0 THEN
        RAISE EXCEPTION 'S7 % 的注释里要有回滚和「-- >>> i42 undo」「-- <<< i42 undo」两个记号', t;
    END IF;
    RAISE NOTICE '✓ S7 备份表开了 RLS, 默认授权下 anon / authenticated 也碰不到, 注释带回滚';
END $$;

-- ═══ 收尾 (备份表不删, 见文件头) ═══════════════════════════════════════════════
RESET TIME ZONE;
DELETE FROM truth_vault.undeclared_fields_quarantine WHERE feishu_record_id LIKE 'CII42\_%';
DELETE FROM truth_vault.audit_log WHERE table_name = 'projects' AND row_id IN (SELECT project_id FROM cii42_projects);
DELETE FROM truth_vault.projects WHERE project_id IN (SELECT project_id FROM cii42_projects);
DO $$ BEGIN RAISE NOTICE '✓ check_quarantine_close_i42.sql: S1–S7 全过 (夹具的行已清, 备份表留给下一步的 #92 / #92b)'; END $$;
