INSERT INTO truth_vault.projects (project_id, brand, product, category)
  VALUES ('CI_V14', 'b', 'p', '其他') ON CONFLICT DO NOTHING;
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier, tier_source, publish_time, data_quality_flags) VALUES
  ('CI_V14_ticket_bao',  'CI_V14', 'c', '爆',   '状态字段', '2026-09-01', '{"comment_maintained": true, "comment_maintained_routes": ["铺评工单"]}'),
  ('CI_V14_both_bao',    'CI_V14', 'c', '大爆', '状态字段', '2026-09-01', '{"comment_maintained": true, "comment_maintained_routes": ["起量后干预", "铺评工单"]}'),
  ('CI_V14_boost_bao',   'CI_V14', 'c', '大爆', '状态字段', '2026-09-01', '{"comment_maintained": true, "comment_maintained_routes": ["起量后干预"]}'),
  ('CI_V14_nokey_bao',   'CI_V14', 'c', '爆',   '状态字段', '2026-09-01', NULL),
  ('CI_V14_emptyroutes', 'CI_V14', 'c', '爆',   '状态字段', '2026-09-01', '{"comment_maintained": false}'),
  ('CI_V14_ticket_ref',  'CI_V14', 'c', '参考', '状态字段', '2026-09-01', '{"comment_maintained": true, "comment_maintained_routes": ["铺评工单"]}');
