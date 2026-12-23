INSERT INTO truth_vault.projects (project_id, brand, product, category)
  VALUES ('CI_V15', 'b', 'p', '其他') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier, tier_source, raw_extra, data_quality_flags, interactions) VALUES
  ('CI_V15_pa',        'CI_V15', 'c', '趴',     '状态字段', '{}',  NULL, 5),
  ('CI_V15_pa2',       'CI_V15', 'c', '趴',     '状态字段', '{}',  NULL, 9),
  ('CI_V15_clean',     'CI_V15', 'c', '爆',     '状态字段', '{}',  NULL, 500),
  ('CI_V15_a_rawnull', 'CI_V15', 'c', '爆',     '状态字段', NULL,  NULL, 500),
  ('CI_V15_b_tsnull',  'CI_V15', 'c', '爆',     NULL,       '{}',  NULL, 500),
  ('CI_V15_c_synth',   'CI_V15', 'c', '大爆',   '状态字段', '{"_tier_source_raw": "伪500评"}', '{"synthetic": true}', 500),
  ('CI_V15_d_route',   'CI_V15', 'c', '爆',     '状态字段', '{}',  '{"comment_maintained": true, "comment_maintained_routes": ["铺评工单"]}', 500),
  ('CI_V15_boost',     'CI_V15', 'c', '爆',     '状态字段', '{}',  '{"comment_maintained": true, "comment_maintained_routes": ["起量后干预"]}', 500),
  ('CI_V15_fake',      'CI_V15', 'c', '爆',     '状态字段', '{"_tier_source_raw": "伪爆贴500"}', '{"synthetic": true}', 500),
  ('CI_V15_infer',     'CI_V15', 'c', '爆',     '数值推断', '{}',  NULL, 500),
  ('CI_V15_lowint',    'CI_V15', 'c', '爆',     '状态字段', '{}',  NULL, 4),
  ('CI_V15_pinggu',    'CI_V15', 'c', '评估中', '状态字段', '{}',  NULL, 500);
