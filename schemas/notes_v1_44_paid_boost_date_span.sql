-- truth_vault v1.44 · 投流视图认得「开投时间」里的一段日子:「12/10-12/12」算一次投流, 日子 = 开投那天 (D-252, 2026-12-22)
-- ════════════════════════════════════════════════════════════════════
-- 为什么:
--   聚光一单投几天, 执行在「开投时间」里填的是「12/10-12/12」。v1_43 只认单个日子, 这种整格读不出来:
--   v_paid_boost_events 里没有这一次, 只写了日子段的那几篇看着像没投过。linkcheck 面板 2026-12-22 起认这种写法
--   (xhsearch/boosts.py 的 date_span), 这里照同一套规则认, 两边数出来一样。
-- 改什么 (只换 1 个函数的函数体、加 1 个函数, 不改任何表, 两张视图的定义一个字不动):
--   1. 新增 truth_vault.tv_parse_boost_day_text(s, anchor, today) → (at_cn, year_rule): 就是 v1_43 里认「一个日子」的那一段,
--      原样搬出来, 好给日子段的两头共用。认得的写法不多不少。
--   2. CREATE OR REPLACE truth_vault.tv_parse_boost_start_elem (签名不变): 先照旧当一个日子认; 认不出再当一段日子认:
--        · 中间的连接号: - ~ ～ – — － 至 到 (两边可以有空格); 日子里自己带「-」的 (2026-12-3-2026-12-5) 从每个连接号试着拆,
--          两头都读得出才算。
--        · 前一头: v1_43 认得的任何一种日子 (可以带钟点); 不写年的照旧按发布日推年份。
--        · 后一头: 同样的写法, 或者只写几号 (12/10-12); 不写年的跟着前一头那一年, 比前一头早就是下一年 (12/30-1/2)。
--        · 后一头比前一头早、或者含两头超过 92 天 → 认不出 (NULL), 和写「下周」一样对待。
--        · 读出来的是前一头 (开投那天, 前一头写了钟点就带上)。投到哪天只用来核这一段对不对, 不往外给; 投到哪天在今天以后
--          (还没投完) 照样认。
--      v_paid_boost_events 照旧一个日子一行, 所以一段日子 = 一次投流; 开投那天照旧要在 [发布北京日, 北京今天] 内。
--   3. tv_parse_boost_count_elem 不用改:「开投时评论」写成「12/10-12/12 30」时, 日子那一半本来就交给上面这个函数认,
--      认出来就是 12-10 那次的 30; 只写一个数的照旧按先后对。
-- 隐私与 G5 边界: 和 v1_43 一样, 只读「开投时间」「开投时评论」「投流结果」; G-26 的金额两列不进任何视图或 SQL。
--   两个函数对 PUBLIC / anon / authenticated 无权限, 仅授权 service_role。
-- 幂等与顺序: 在 v1_43 之后跑; 整份可以重复跑, 结果一致。之后别再单独重跑 v1_43 (它会把函数换回只认单个日子的那一版);
--   真重跑了, 再跑一遍本文件即可。
-- ════════════════════════════════════════════════════════════════════

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_boost_day_text(s text, anchor date, today date,
                                                               OUT at_cn timestamp, OUT year_rule text)
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    dp text;
    m text[];
    d date;
    hh int := 0;
    mi int := 0;
    ss int := 0;
    od record;
BEGIN
    dp := btrim(s, E' \t\r\n');
    IF dp IS NULL OR dp = '' THEN
        RETURN;
    END IF;
    -- 后面带钟点的先拆开: 日子和钟点之间要有空格 / T, 或者紧跟在「日」后面
    m := regexp_match(dp, '^(.+?)(?:[ T]+|日)([0-9]{1,2})[:：]([0-9]{1,2})(?:[:：]([0-9]{1,2}))?$');
    IF m IS NOT NULL THEN
        dp := btrim(m[1]);
        hh := m[2]::int;
        mi := m[3]::int;
        ss := coalesce(m[4]::int, 0);
        IF hh > 23 OR mi > 59 OR ss > 59 THEN
            RETURN;
        END IF;
    END IF;
    m := regexp_match(dp, '^([0-9]{4})(?:[/.-]|年)([0-9]{1,2})(?:[/.-]|月)([0-9]{1,2})日?$');
    IF m IS NOT NULL THEN
        d := truth_vault.tv_safe_date(m[1]::int, m[2]::int, m[3]::int);
        IF d IS NULL THEN
            RETURN;
        END IF;
        at_cn := d::timestamp + make_interval(hours => hh, mins => mi, secs => ss);
        year_rule := 'explicit';
        RETURN;
    END IF;
    m := regexp_match(dp, '^([0-9]{1,2})(?:/|月)([0-9]{1,2})日?$');
    IF m IS NULL THEN
        RETURN;
    END IF;
    SELECT * INTO od FROM truth_vault.tv_parse_ops_date(to_jsonb(m[1] || '/' || m[2]), anchor, today);
    IF od.d IS NULL THEN
        RETURN;
    END IF;
    at_cn := od.d::timestamp + make_interval(hours => hh, mins => mi, secs => ss);
    year_rule := od.year_rule;
END;
$$;

CREATE OR REPLACE FUNCTION truth_vault.tv_parse_boost_start_elem(elem jsonb, anchor date, today date,
                                                                 OUT at_cn timestamp, OUT year_rule text)
    LANGUAGE plpgsql IMMUTABLE
    SET search_path = ''
AS $$
DECLARE
    span_days constant int := 92;    -- 一段日子最长几天 (含两头); 和 linkcheck boosts.SPAN_DAYS 一样
    s text;
    n numeric;
    i int;
    head record;
    tail text;
    first_day date;
    last_day date;
BEGIN
    IF elem IS NULL OR jsonb_typeof(elem) NOT IN ('number', 'string') THEN
        RETURN;
    END IF;
    IF jsonb_typeof(elem) = 'number' THEN
        n := (elem #>> '{}')::numeric;
    ELSE
        s := btrim(elem #>> '{}', E' \t\r\n');
        IF s ~ '^[0-9]{10,13}$' THEN
            n := s::numeric;
        END IF;
    END IF;
    IF n IS NOT NULL THEN
        IF n >= 946684800000 AND n < 4102444800000 THEN
            at_cn := date_trunc('second', to_timestamp((n / 1000.0)::double precision) AT TIME ZONE 'Asia/Shanghai');
        ELSIF n >= 946684800 AND n < 4102444800 THEN
            at_cn := date_trunc('second', to_timestamp(n::double precision) AT TIME ZONE 'Asia/Shanghai');
        END IF;
        IF at_cn IS NOT NULL THEN
            year_rule := 'explicit';
        END IF;
        RETURN;
    END IF;
    IF s IS NULL OR s = '' THEN
        RETURN;
    END IF;
    -- 先整个当一个日子认 (「2026-12-3」自己就带「-」), 认不出再当一段日子拆
    SELECT * INTO head FROM truth_vault.tv_parse_boost_day_text(s, anchor, today);
    IF head.at_cn IS NOT NULL THEN
        at_cn := head.at_cn;
        year_rule := head.year_rule;
        RETURN;
    END IF;
    FOR i IN 2 .. length(s) - 1 LOOP
        CONTINUE WHEN strpos('-~～–—－至到', substr(s, i, 1)) = 0;
        SELECT * INTO head FROM truth_vault.tv_parse_boost_day_text(left(s, i - 1), anchor, today);
        CONTINUE WHEN head.at_cn IS NULL;
        first_day := head.at_cn::date;
        tail := btrim(substr(s, i + 1), E' \t\r\n');
        IF tail ~ '^[0-9]{1,2}日?$' THEN                 -- 只写几号: 和前一头同一个月
            tail := extract(month FROM first_day)::int || '/' || rtrim(tail, '日');
        END IF;
        -- 后一头不写年的, 拿前一头当锚: 不早于它就是同一年, 否则下一年; today 给到这一段最晚能到的那天, 不拿今天卡它
        SELECT p.at_cn::date INTO last_day
          FROM truth_vault.tv_parse_boost_day_text(tail, first_day, first_day + span_days - 1) AS p;
        IF last_day >= first_day AND last_day - first_day < span_days THEN
            at_cn := head.at_cn;
            year_rule := head.year_rule;
            RETURN;
        END IF;
    END LOOP;
END;
$$;

REVOKE ALL ON FUNCTION truth_vault.tv_parse_boost_day_text(text, date, date) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION truth_vault.tv_parse_boost_start_elem(jsonb, date, date) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_boost_day_text(text, date, date) TO service_role;
GRANT EXECUTE ON FUNCTION truth_vault.tv_parse_boost_start_elem(jsonb, date, date) TO service_role;
