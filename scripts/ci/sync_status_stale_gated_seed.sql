INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_V19', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, tier, tier_source, publish_time, synced_to_ssll_at, data_quality_flags) VALUES
  ('CI_V19_stale',   'CI_V19', 'c', '趴',   '状态字段', now(), now(), NULL),
  ('CI_V19_stale2',  'CI_V19', 'c', '爆',   '状态字段', now(), now(), '{"comment_maintained_routes": ["铺评工单"]}'),
  ('CI_V19_gated',   'CI_V19', 'c', '爆',   '状态字段', now(), NULL,  '{"comment_maintained_routes": ["铺评工单"]}'),
  ('CI_V19_gated2',  'CI_V19', 'c', '大爆', '状态字段', now(), NULL,  '{"synthetic": true}'),
  ('CI_V19_pending', 'CI_V19', 'c', '爆',   '状态字段', now(), NULL,  '{"comment_maintained_routes": ["起量后干预"]}'),
  ('CI_V19_synced',  'CI_V19', 'c', '爆',   '状态字段', now(), now(), NULL),
  ('CI_V19_old',     'CI_V19', 'c', '爆',   '状态字段', now() - interval '2 years', now(), NULL);
