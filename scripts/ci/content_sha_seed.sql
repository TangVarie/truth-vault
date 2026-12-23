CREATE TEMP TABLE v23_cases AS
    SELECT c ->> 'label' AS label, c ->> 'title' AS title, c ->> 'raw_content' AS raw, c ->> 'sha' AS sha
    FROM jsonb_array_elements(:'cases'::jsonb) c;
DO $$
DECLARE bad text;
BEGIN
    IF (SELECT count(*) FROM v23_cases) < 10 THEN RAISE EXCEPTION 'v1.23: 夹具没读进来'; END IF;
    SELECT string_agg(label, ',') INTO bad FROM v23_cases WHERE truth_vault.tv_content_sha(title, raw) <> sha;
    IF bad IS NOT NULL THEN RAISE EXCEPTION 'v1.23: SQL 指纹和 Python (_common.content_sha) 不一样: %', bad; END IF;
END $$;
INSERT INTO truth_vault.projects (project_id, brand, product, category) VALUES ('CI_V23', 'b', 'p', '保健品');
INSERT INTO truth_vault.notes (note_id, project_id, raw_content, essence_annotated_at) VALUES
  ('CI_V23_rewrite',  'CI_V23', '排期时写的旧正文',                     now()::timestamp - interval '1 day'),
  ('CI_V23_ws',       'CI_V23', '维生素D每天吃多少？ #维生素[话题]#',    now()::timestamp - interval '1 day'),
  ('CI_V23_same',     'CI_V23', '没动过的正文',                         now()::timestamp - interval '1 day'),
  ('CI_V23_before',   'CI_V23', '先改的正文一',                         NULL),
  ('CI_V23_never',    'CI_V23', '还没标过',                             NULL),
  ('CI_V23_reverted', 'CI_V23', '改了又改回来',                         now()::timestamp - interval '1 day'),
  ('CI_V23_title',    'CI_V23', '正文没动',                             now()::timestamp - interval '1 day');
UPDATE truth_vault.notes SET raw_content = '飞书里整段改写过的新正文' WHERE note_id = 'CI_V23_rewrite';
UPDATE truth_vault.notes SET raw_content = E'维生素D 每天吃多少?\n#维生素' WHERE note_id = 'CI_V23_ws';
UPDATE truth_vault.notes SET raw_content = '中间版本' WHERE note_id = 'CI_V23_reverted';
UPDATE truth_vault.notes SET raw_content = '改了又改回来' WHERE note_id = 'CI_V23_reverted';
UPDATE truth_vault.notes SET title = '后来加的标题' WHERE note_id = 'CI_V23_title';
UPDATE truth_vault.notes SET raw_content = '先改的正文二' WHERE note_id = 'CI_V23_before';
UPDATE truth_vault.notes SET essence_annotated_at = now()::timestamp + interval '1 hour' WHERE note_id = 'CI_V23_before';
CREATE TABLE public.ci_v23_before AS
    SELECT note_id, updated_at,
           (SELECT count(*) FROM truth_vault.audit_log a WHERE a.table_name = 'notes' AND a.row_id = n.note_id) AS n_audit
    FROM truth_vault.notes n WHERE project_id = 'CI_V23';
