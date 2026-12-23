# RedTeam DD 团队与工作流设计

## 产品与架构原则

RedTeam DD 将投资人式攻击转化为可审计的产品过程。Agent 决定问什么、怎样拆解语义和怎样补强；Python 决定能否分派、证据是否有效、数值是否冲突、覆盖是否达标以及能否交付。

系统采用 `Pipeline + Parallel + Router + Evaluator–Optimizer + Supervisor–Workers + Delegation + Debate`，以持久状态、确定性门禁和 Evo 为底座。

## 带注释的团队与工作流图

```mermaid
flowchart TD
    H[Founder / FA<br/>任务、预算、政策、关键判断与最终签收]
    O[Orchestrator<br/>主会话 + Python Controller<br/>唯一状态推进者]
    CH[Contradiction Hunter<br/>跨材料断言与矛盾候选]
    EA[Evidence Auditor<br/>证据充分性与 E0-E3 降级]
    AB[Assumption Breaker<br/>隐含假设与证据绑定追问]
    G[Python Gates<br/>身份、哈希、预算、schema、写路径]
    R[Fresh Reviewer<br/>独立攻击复核与仲裁]
    C[Defense Coach<br/>仅读冻结缺口投影<br/>不读攻击推理或私密原文]
    D[Fresh Delivery Reviewer<br/>审核精确报告和冻结交付包]
    E[Evo Controller<br/>捕获、对照评估、采用或保留、回滚]

    H --> O
    O --> G
    G --> CH
    G --> EA
    G --> AB
    CH --> ARB[Arbitration Gate<br/>去重、关联、保留冲突]
    EA --> ARB
    AB --> ARB
    ARB --> R
    R -->|REVISE，消耗预算| O
    R -->|ACCEPT 且覆盖达标| C
    C --> D
    D -->|REVISE| C
    D -->|ACCEPT| H
    H -->|明确批准| M[delivery-manifest.json<br/>绑定输入、版本、复核与结论]
    M --> E
    E -->|经评估且 founder 批准| O
```

## 角色契约

### Orchestrator

- **输入：** 客户任务、材料清单、预算、追问树、覆盖度和 worker 摘要。
- **输出：** 下一节点、角色分派、repair packet、状态和交付路由。
- **工具与技能：** controller CLI、状态机、锁、门禁、调度与预算规则。
- **知识来源：** `.redteam/state.json`、tree、trials、trace 和 worker artifact 索引。
- **权限：** 只有 Python Controller 可以提交状态；主会话不能直接修改 worker 工件或绕过门禁。

### Contradiction Hunter

- **输入：** 目标断言、相关内外材料和访谈片段。
- **输出：** 结构化断言与 `NUMERIC / STATUS / TEMPORAL / SCOPE / DISCLOSURE` 候选。
- **工具与技能：** 只读材料、写指定 attack artifact；语义对齐与矛盾拆解。
- **知识来源：** 当前节点和请求允许的证据。
- **权限：** 不修改材料、状态或最终报告；数值判定由 Python 完成。

### Evidence Auditor

- **输入：** 请求中的全部目标断言及允许引用的证据。
- **输出：** 支持程度、claimed/actual evidence level、降级和证据缺口候选。
- **工具与技能：** 证据阶梯、point-in-time 审核、引用充分性检查。
- **知识来源：** evidence index、哈希、日期和被引用材料。
- **权限：** 必须覆盖所有请求断言；不能将公司自述自动升为第三方证据。

### Assumption Breaker

- **输入：** 叙事、目标事实、行业问题 rubric 和已有证据。
- **输出：** 隐含假设及绑定 `expected_evidence_fields` 的专业追问。
- **工具与技能：** 假设拆解与专家问题模板。
- **知识来源：** 请求允许的材料和问题库。
- **权限：** 不替公司回答，不虚构技术参数或专家意见，不作最终 verdict。

### Defense Coach

- **输入：** 冻结树投影、缺口、覆盖矩阵和允许的证据索引。
- **输出：** `defense-playbook.md` 及结构化返回。
- **工具与技能：** 缺口补强、答辩策略和外发口径修正。
- **知识来源：** 不含攻击手内部推理，不含 `internal_private/` 原文。
- **权限：** 只写指定 playbook 和返回；缺口必须保留为缺口，不能编造证据。

### Fresh Reviewer

- **输入：** 冻结候选、Python 结果和引用证据；交付阶段读取冻结交付包。
- **输出：** `ACCEPT / REVISE`、结构化 findings、冲突 resolutions 和精确哈希。
- **工具与技能：** 独立证据复核、覆盖审查、仲裁与交付审查。
- **知识来源：** 当前 fresh context 中明确允许的 artifact。
- **权限：** 只写 review artifact；不能修改候选、报告、状态或原始输入。

## 状态、预算与恢复

- 状态修改经过单写者锁、`expected_revision`、临时文件、`fsync` 和原子替换。
- 时间、攻击轮数、canonical 节点数、节点操作重试和复核轮数均在 transition 检查。
- 只有仍有必需工作而预算阻止继续时，才进入 `EXHAUSTED + INCONCLUSIVE`。
- 恢复四锚：saved state、worker status、actual artifacts、raw inputs + package version。
- 五分类：Verified、Pending、Running、Missing、Inconsistent。
- 残缺 trace 保留原件后修复；过期报告进入 quarantine，不消耗当前重试预算。
- `PAUSED` 可恢复；`COMPLETED / EXHAUSTED / CANCELLED` 不自动恢复。

## 覆盖与结论分离

覆盖使用 D1/D2/D3，证据使用 E0–E3。`COVERED + CONTRADICTION` 是合法状态：系统完成了检查，公司材料仍需修复。

最终状态：

- `COMPLETED + READY`
- `COMPLETED + NEEDS_WORK`
- `EXHAUSTED + INCONCLUSIVE`

技术或财务缺少 E3 证据可形成 `NEEDS_WORK`，不会阻止系统完成一次高质量红队检查。

## Evo 与回滚

1. 从真实运行与用户反馈捕获不可变证据。
2. 区分一次性修复与可复用弱点，candidate 的可编辑行为改动最多 3 个文件。
3. 在相同开发集与冻结 held-out 上比较 baseline/candidate。
4. 代码测试不足以证明 prompt 改进；行为指标、全部尝试和独立复核都需留痕。
5. 证据支持时由 founder 批准采用，否则保留当前版本。
6. 新运行使用新版本，旧运行保持版本绑定；归档支持已验证回滚。
