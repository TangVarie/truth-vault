DO $$
BEGIN
  -- ① 列在, 且【可空】: NULL 的语义是"这行不是本次算出来的"(历史行 / 缓存命中)。
  --    设成 NOT NULL DEFAULT 0 会把分布污染成一堆 0, 而这列存在的唯一理由
  --    就是拿它定超时值 —— 掺了 0 就又只能拍脑袋了。
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                 WHERE table_schema='truth_vault'
                   AND table_name='flywheel_librarian_cache'
                   AND column_name='select_ms') THEN
    RAISE EXCEPTION 'select_ms 列不见了';
  END IF;
  IF EXISTS (SELECT 1 FROM information_schema.columns
             WHERE table_schema='truth_vault'
               AND table_name='flywheel_librarian_cache'
               AND column_name='select_ms' AND is_nullable='NO') THEN
    RAISE EXCEPTION 'select_ms 不该是 NOT NULL —— NULL 是"非本次计算"的语义';
  END IF;
  -- ② 写得进去, 也读得出来(定超时值那个分位数查询真的能跑)
  INSERT INTO truth_vault.flywheel_librarian_cache
    (cache_key, consumer, project_id, brief_digest, library_version, selected, select_ms)
  VALUES ('k-cold', 'deskcore', 'p', 'd', 'v', '[]'::jsonb, 22000),
         ('k-warm', 'deskcore', 'p', 'd', 'v', '[]'::jsonb, NULL);
  IF (SELECT count(*) FROM truth_vault.flywheel_librarian_cache
      WHERE select_ms IS NOT NULL) <> 1 THEN
    RAISE EXCEPTION '冷/热两行没分开 —— 命中缓存那行不该有 select_ms';
  END IF;
  PERFORM percentile_cont(0.95) WITHIN GROUP (ORDER BY select_ms)
    FROM truth_vault.flywheel_librarian_cache WHERE select_ms IS NOT NULL;
  DELETE FROM truth_vault.flywheel_librarian_cache WHERE cache_key IN ('k-cold','k-warm');
  RAISE NOTICE '  ✓ v1.16: select_ms 可空 / 冷热分得开 / 分位数查询能跑';
END $$;
