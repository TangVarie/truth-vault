# 四库合并收口交接 · 2026-11-30 晚

> 快照时间：**2026-11-30 15:40 UTC（北京时间 23:40）**。本说明由协助 owner 处理 11-30 晚 GitHub PR 积压与 Railway 告警的会话编写，四库入口与长期规矩仍以 [docs/handoff-2026-11-22-four-repos.md](handoff-2026-11-22-four-repos.md) 和 [OPEN-ITEMS.md](../OPEN-ITEMS.md) 为准。本文专门记录 **11-30 晚 5 个 PR 的合并方式、冲突解法、顺手修掉的 Codex 隐患、部署核验结果，以及留给下一个会话直接接手的事项**。
>
> 为避免与进行中的周检草稿 `TangVarie/truth-vault#325` 冲突，本 PR 不再修改 `OPEN-ITEMS.md` / `CURRENT_STATE.md` / `DECISIONS.md`（`#324` 已在 `OPEN-ITEMS.md` 顶部写入主要交接横幅；`#325` 合入 `main` 时可顺手把下面 `aw#186` 的最终 SHA 和部署结果补齐）。

---

## 1. 11-30 晚已收口的 5 个 PR（均在 15:00 UTC 后以 Squash 合并，已全部部署绿灯）

| 顺序 | PR | 合并方式与时间（UTC） | 合并后默认分支 SHA | 关键处理说明 | 部署核验（Commit Status） |
| --- | --- | --- | --- | --- | --- |
| 1 | [TangVarie/JevforCoentent#45](https://github.com/TangVarie/JevforCoentent/pull/45)<br>`external-corpus.yml` 超时 40→60m（S-18） | Squash · `15:05:57Z` | `41191e131788e86ffb3aa3af20cdbc79f7ffc0a8` | 分支历史含 2 条 `TEMP: TikHub search parameter probe` 探测提交及 2 条 revert；用 Squash 保持 `main` 历史干净，净 diff 仅 2 行，拒跑窗口测试动态读取 `timeout-minutes` 通过。 | Railway `judge` `success`（`15:06:54Z`） |
| 2 | [TangVarie/autowriter#185](https://github.com/TangVarie/autowriter/pull/185)<br>W-62 ① 只读跑数脚本（不接线） | 转 Ready + Squash · `15:05:58Z` | `36880a00d927cf2cd93cc7c27090180424b363c9` | 已与 TV 侧 `.github/workflows/phrase-dryrun.yml`（CLI 参数、退出码 0/2/3/4、全 ASCII JSON 输出、`requirements-phrase-dryrun.txt` 依赖）逐项对拍无误。按 `phrase-dryrun.yml` 第 120 行的 `--first-parent` 要求用 Squash 合并；**这串 40 位 SHA 就是 W-62 冒烟和 12-07 正式跑要填的 `aw_sha`**。 | Railway `autowriter`（`15:08:30Z`）& `victorious-delight`（`15:08:07Z`）均 `success` |
| 3 | [TangVarie/truth-vault#323](https://github.com/TangVarie/truth-vault/pull/323)<br>I-36 / I-37 封面比对 + D-188 / D-187 补 / S-23 | Squash · `15:05:57Z` | `1243ab2613554f4cea273ae80dc7d105e8a5ec23` | 3 轮 Codex 复审的 4 条 P2 意见均已修复并 Resolved，最新 commit `862048a` 通过 Codex + CI 全绿；先于 `#324` 合入 `main`。 | 随 `#324` 一并完成部署 |
| 4 | [TangVarie/truth-vault#324](https://github.com/TangVarie/truth-vault/pull/324)<br>`/librarian` 回 `external_shelf` + D-189 记录 | 合 `main` 解冲突 + 转 Ready + Squash · `15:17:00Z` | `91180821691da1a4d2e29794b73f7208b63a9ce2` | 合入最新 `main`（含 `#323`）并解完两处文档冲突（见第 2 节），在 `OPEN-ITEMS.md` 写入 `aw#185` 的 40 位 SHA 与交接横幅；转 Ready 后实跑全套 CI（Python / SQL / YAML / Vercel）与 Codex 复审（commit `730c0d7`，无发现）全部通过。 | Railway `librarian`（`15:17:47Z`）、`tv-worker`（`15:17:39Z`）、`onboarder`（`15:17:38Z`）+ Vercel（`15:17:26Z`）全部 `success` |
| 5 | [TangVarie/autowriter#186](https://github.com/TangVarie/autowriter/pull/186)<br>D-189 配套：批量改稿查重 + 1000 字蒸馏 + 借卡提示 | 转 Ready → 修 Codex P2 → 复审通过 + Squash · `15:22:20Z` | `b3c09ad0f72c54a18613b003d303ca99ef84946f` | 转 Ready 后 Codex 抓出一个真实的 P2 隐患（见第 3 节），在 `c203493` 修复并补 3 条回归测试、更新 `docs/deskcore.md` §3.42；CI（run `46448446893`）全绿且 Codex 复审通过（`c203493794`，无新发现），线程标 Resolved 后合入。 | Railway `autowriter`（`15:23:58Z`）& `victorious-delight`（`15:23:34Z`）均 `success` |

---

## 2. `#323` 与 `#324` 文档冲突的处理方式

* `DECISIONS.md`：按编号顺序完整保留两边内容，结构为 `D-187` → `D-187「11-30 补」`（来自 `#323`）→ `D-188`（来自 `#323`）→ `D-189`（来自 `#324`），未删除任何条目。
* `OPEN-ITEMS.md`：保留 `#323` 与 `#324` 两条 `11-30 晚` 横幅，在顶部追加了一条 `11-30 晚（15:00 UTC 后合并收口与交接）` 横幅，并把 `aw#185` 的 40 位 SHA 补进了第 0 节的「W-62 ① 冒烟」和「12-07 周一」两行。
* `CURRENT_STATE.md`：两边改动无冲突，自动合并后保留了 `#323` 对首图特征行的更新与 `#324` 新增的 D-189 行。

---

## 3. `autowriter#186` 顺手拦截并修复的 Codex P2 隐患

* **问题**：`#186` 原先只把 `build_distillation_task` 的单篇正文上限从 400 字提到 `DISTILL_BODY_CHARS = 1000`。但 DSH 客户端的 `tool-result-pruner`（`clients/dsh-plugin/presets/writing-desk.patch.yml` 与 `compat-021` 均为 `thresholdChars: 8192`、`headChars: 4096`、`tailChars: 1024`）会在整份工具回包超过 8192 字符时裁掉中间段。8 对约 600 字的精修会把 `record_edit` / `my_style` 撑到 > 10,000 字符——中间几对精修被裁掉，而尾巴上的 `edit_ids` 仍保留在最后 1024 字符内，模型调用 `save_my_style` 会把没看过的精修静默销账。
* **修法**（`autowriter` commit `c203493`，已随 `#186` Squash 进 `b3c09ad`）：
  * 在 `deskcore/core.py` 新增 `DISTILL_RESULT_BUDGET_CHARS = 7800` 与纯辅助函数 `_distill_task_payload`；
  * `build_distillation_task` 按整份工具回包（`json.dumps(..., ensure_ascii=False, indent=2)`）的长度贪心装入完整精修对；`record_edit` 和 `my_style` 各自把包含外层字段（含 `my_style` 的 `shared_calibration` 与 `my_calibration`）的完整外壳经 `_envelope` 传入计算；
  * `edit_ids` / `edit_count` 只列本批完整装下的对子，剩余的靠 `more_pending` / `note` 留给下一批吸收；单条超大或旧笔记过长时仍保底返回第 1 对，防止分页卡死；
  * `tests/test_style_distillation_safety.py` 补了 3 条回归测试（8×600 字跨 `record_edit` 与多轮 `my_style`/`save_my_style` 收敛、大 `shared_calibration`/`my_calibration` 计入预算、单条超大保底前进），`docs/deskcore.md` §3.42 已同步。
* **给 TV 记录的小补缺**：`TV#324` 在 `aw#186` 修复前 5 分钟合入，因此 TV `DECISIONS.md` 的 D-189 和 `CURRENT_STATE.md` 仍写着「`aw#186` 开了、没合」，尚未补记 `b3c09ad` 和这条 `DISTILL_RESULT_BUDGET_CHARS = 7800` 分页补修——下一轮更新 TV 文档（例如合并 `#325` 或做 W-69 ④ 部署核验）时顺手补一句即可。

---

## 4. 留给下一个会话的 5 件待跟进事项

1. **`truth-vault/.github/workflows/ci.yml` 体积余量仅剩 ~522 字节**：合完 `#323` 后 `ci.yml` 为 **504,478 字节**（上限 `505,000` 字节）。下一个往 `ci.yml` 新增检查步骤的 PR 大概率直接撞线，动 `ci.yml` 前需要先拆出一部分内联脚本。
2. **W-62 ① 冒烟现在随时可以跑**（避开 `13:50–15:00 UTC` tv-sync 窗口）：从 `truth-vault` `main` 手动触发 `W-62 phrase dry-run`（`.github/workflows/phrase-dryrun.yml`），`mode=smoke`，`aw_sha` 填 `36880a00d927cf2cd93cc7c27090180424b363c9`。
3. **D-189 部署后三项只读核验（W-69 ④）**：`TV#324`（`9118082`）与 `aw#186`（`b3c09ad`）现均已在 Railway 部署成功，可按 `OPEN-ITEMS.md` 第 0 节「D-189 两个 PR 合了部署之后」那一行逐项只读核验（路觅 `external_shelf=unregistered` + 借卡提示、途鸽不带提示、批量改稿查重无旧版 warn、>400 字蒸馏材料完整），核完后关 `AU-F11`。
4. **Railway `linkcheck` 定时任务 11-30 13:52 UTC（北京 21:52）闪崩复查**：
   * 当天全部 Railway 服务里唯一报过 `failure` 的是项目 `飞书表单链接检查`（`91b04aa2-3b1e-4057-a537-49f299388171`）下的 cron 服务 `linkcheck`（`a276c523-2db8-4916-bd57-1d00281fb38c`），部署 `f3442547-b7b5-4b06-a667-739edc6e0980` 在 `13:52:24 UTC` 报 `Deployment failed`；
   * 3 分钟后的下一轮 `72b00ec6-5287-4121-a56b-b89206329473`（`13:55:33 → 13:55:54 UTC`）已自动恢复并 `success`，同项目面板服务 `courageous-harmony` 无故障；
   * 本次收口环境无 Railway token，未拉取 `f3442547` 容器日志；有 Railway 权限的会话或通过面板「运行历史」可核一下 21:52 是哪张表触发了退出码 1（对照 `linkcheck` PR #95 飞书 `1255001` 抖动）。
5. **收口期间其他会话新开的 2 个 Draft PR（本次未动）**：
   * [TangVarie/autowriter#187](https://github.com/TangVarie/autowriter/pull/187)（Draft，标题标明 `[DO NOT MERGE before 12-07]`，W-62 ②③ D-188）；
   * [TangVarie/truth-vault#325](https://github.com/TangVarie/truth-vault/pull/325)（Draft，11-30 周检读数记录；开于 `#324` 合并前几秒，后续准备合入前需合并最新 `main` `9118082` 解 `OPEN-ITEMS.md` / `CURRENT_STATE.md` / `DECISIONS.md` 冲突）。
