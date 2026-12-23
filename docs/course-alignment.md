# 课程要求与实现证据对照

本文件把 `FinalProject.pdf` 与 `3_long_workflows.pdf` 的要求映射到可复核实现。证据文件是精选封存记录，不是运行时临时日志。

## Final Project

### 1. 公司、客户与产品

- 根目录 `README.md` 包含 founder 岳鑫、学号、客户、产品、依赖、运行方式、文件导览和 GitHub URL。
- 真实财务需求：创始人和 FA 在路演前发现材料矛盾、披露失实和证据缺口。
- 质量标准与交付物在 README 和 `docs/architecture.md` 中明确。

### 2. Agent 团队与工作流

- `docs/architecture.md` 提供带注释的 Mermaid 团队图。
- 每个角色均说明输入、输出、工具、技能、知识来源、权限和交接关系。
- Markdown 角色契约位于 `firm/redteam-dd/agents/` 与 `skills/`。
- Python 负责计算、门禁、路由、状态和评分，位于 `runtime/`、`scripts/` 和 `tools/`。
- founder 保留任务、预算、关键假设挑战、Evo 采用和最终签收。

### 3. 原型与完整 Git 历史

- 开发历史包含设计、骨架、门禁、角色、修复、恢复、交付和 Evo 提交。
- 最终 ZIP 使用 `24300660023-aic.zip`，包含完整 `.git/`。
- 合成材料不包含真实客户数据或凭据。

## Lecture 3：Harness、Loop、Graph

### Works

| 实现 | 证据 |
| --- | --- |
| 插件真实注册和加载 | `evidence/bootstrap/v0.1.1/tui-plugin-info.txt` |
| 最小攻击与独立复核闭环 | `evidence/vertical-slice/v0.3.1/verification.json` |
| 三角色并行、100% 返回和仲裁 | `evidence/team/v0.5.1/verification.json` |
| Defense Coach、最终复核与 founder 签收 | `evidence/delivery/v0.6.0/verification.json` |

### Can Be Checked

| 控制 | 实现与证据 |
| --- | --- |
| 输入只读和 SHA-256 | `runtime/inputs.py`；`test_input_change_blocks_transition` |
| 角色身份和写路径 | `runtime/identity.py`；`test_wrong_attack_request_id_is_blocked` |
| 冻结候选不可篡改 | `test_reviewer_cannot_replace_frozen_candidate` |
| 精确报告交付复核 | `test_changed_final_report_invalidates_delivery_review` |
| 预算与终态 | `runtime/budgets.py`；`test_required_round_beyond_cap_is_exhausted` |
| 锁与原子 checkpoint | `runtime/store.py`、`runtime/controller.py`；`test_controller_lock_blocks_concurrent_writer` |
| 四锚五分类恢复 | `evidence/reliability/v0.7.0/verification.json` |
| 试验和审计记录 | `runtime/trials.py`、`runtime/trace.py` 及各版本封存 trace |

### Improves

| Evo 环节 | 证据 |
| --- | --- |
| 真实运行证据捕获 | `evidence/evo/capture-result.json` |
| baseline 归档 | `evaluation/releases/0.7.1/plugin/` |
| 精确 candidate diff | `evidence/evo/candidate-final.diff` |
| 开发集行为对照 | `evidence/evo/baseline-dev.json`、`candidate-dev.json` |
| held-out 行为对照 | `evidence/evo/baseline-heldout.json`、`candidate-heldout.json` |
| 第一次独立复核发现证据缺口 | `evidence/evo/independent-review.json` |
| 证据修复后 fresh ACCEPT | `evidence/evo/independent-review-v2.json` |
| founder 批准采用 | `evidence/evo/adoption.json` |
| 旧版本阻断与新版本绑定 | `evidence/evo/old-run-version-blocked.json`、`new-run-start.json` |
| 回滚验证 | `evidence/evo/rollback-after-adopt.json` |

## 已执行的端到端结果

- `COMPLETED + NEEDS_WORK`：真实发现 62% 与 68% 的同口径毛利率冲突。
- `EXHAUSTED + INCONCLUSIVE`：预算阻止必需下一步时诚实停止。
- `AWAITING_HUMAN_INPUT`：interactive 不消耗攻击轮数，等待真人检查点。
- `AWAIT_FOUNDER_APPROVAL`：最终复核通过后仍等待 founder。
- `CANCELLED + INCONCLUSIVE`：founder 可拒绝交付。
- 残缺 trace、过期报告和版本不匹配均有独立恢复证据。

这些状态均由实际控制器和测试驱动，不是文档中的虚构结果。
