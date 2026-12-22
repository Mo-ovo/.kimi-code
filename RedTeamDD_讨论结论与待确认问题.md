# DSPF Final Project 讨论结论：`RedTeam DD`（反方尽调室）

> 用途：本文件是 founder 与 AI 助手头脑风暴后的**讨论结论**，将交给 Kimi Code 作为规划输入。
> 状态：公司定位、产品形态、核心架构与多项设计决策已确认；**第 10 节（开放问题）与第 11 节（课件体检问题清单）留给 Kimi Code 对话解决**，请勿在规划前擅自替它定死。
> 依据文件：
> - `D:/windows/Lenovo/大三上/DSPF/FinalProject.pdf`（课程作业要求）
> - `D:/windows/Lenovo/大三上/DSPF/qt-spec.md`（课程提供的参考规范）
> - `D:/windows/Lenovo/大三上/DSPF/下/3_long_workflows.pdf`（Lecture 3，Hulai Zhang，57 页）

---

## 1. 核心判断：课程到底要什么

`qt-spec.md` 是课堂 running example（`qt` + `qtdemo`），不是必须照抄的答案。Final Project 要求"Build Your Own AI-Native Company"：由学生作为 founder & product owner，定义一个来自工作或学习的真实财务需求，做成 Kimi Code 插件形式的原型，并交付完整 Git 历史。

Lecture 3 的评分口径（以 PDF 页序标注）：

1. **Harness 是地基**：第 3 页工程阶梯为 Prompt / Context → **Harness**（hooks · gates · contracts · provenance · state · scripts）→ Loop（time · state · stop rules）+ Graph（topology · who sees what）；第 9 页"Most finance failures come from a weak harness, not a weak model"；第 27 页"Markdown guides models; Python directs workflows, enforces gates, and runs math"。
2. **L3 AI-Native 定义**：第 4–5 页，Human 给 seed idea、task、policy 与最终决策；System 运行 Loop（Orchestrator + Teams + Python Gates + Critic + Saved State + Evo），长跑、可审计、可进化。第 54 页三条验收：**Works / Can Be Checked / Improves**。
3. **显式组合编排模式**：第 11–24 页共 9 种模式，第 22–24 页示范 `qt` 如何逐层组合并说明理由。
4. **可靠性闭环**：第 30 页 checkpoint + trace + 单写者 revision；第 31 页三类预算与 `EXHAUSTED ≠ COMPLETED`；第 33 页 PAUSED / Crash / Terminal 三态；第 34 页四锚对齐 + 五分类恢复；第 32 页 Verified Delivery 绑定输入与版本。
5. **Evo 三段**：第 36 页 Experience to Improvement（区分一次性修复 vs 可复用弱点；Editable surface vs Fixed surface）→ 第 37 页 Test, Adopt and Version（精确 diff、评估、采用或保留）→ 第 38 页 Monitor and Roll Back。
6. **人的位置**：第 52–56 页，数据/代码/初稿交给 AI，流程与系统设计放大产能，**品味、关键假设挑战与最终决策留给人**。
7. **团队规模纪律**：第 10 页"Start with one agent + harness; add agents only for a real bottleneck."每一个 agent 都必须能证明其不可替代性。

**作业硬约束（FinalProject.pdf 第 3 条）**：提交单个 ZIP，命名 `studentID-aic.zip`，包含本地项目文件夹全部交付物与**完整 `.git/` 历史**（不得 shallow clone，不得用 GitHub Download ZIP）；排除凭据、私有客户数据及其他秘密；root `README.md` 需含身份、客户与产品、setup/run 说明、依赖、文件导览与 GitHub URL（如有）；开发全程需有意义的 commits，记录决策、修复与检查。

---

## 2. 公司定义

- **名称**：`RedTeam DD`（反方尽调室）
- **客户**：早期（Pre-A 至 A 轮）创始人，以及站在创始人一侧的 FA 顾问（founder 本人的真实工作场景）
- **要解决的问题**：市面 AI 融资工具几乎都在帮创始人"写材料/润色 BP"，没人把"攻击材料"产品化。真实路演中被投资人当场击穿的，是**材料内部口径矛盾、外发材料与内部真实不一致、证据缺口与未经检验的假设**。这类问题 discovery 高度依赖经验、重复且昂贵。
- **输入端**：五类材料——`internal/`（BP 底稿、财务模型、cap table、合同台账、内部技术说明）、`external/`（对外 BP、teaser、官网、路演 PPT、公开新闻稿）、`interview_memos/`（客户/专家/创始人访谈纪要）、`internal_private/`（可选的内部非公开知识包：测试报告、成本底表、合同底稿）、合成 demo 输入。
- **产品**：路演前的红队压力测试。红队按投资人及行业专家视角发起**多轮递归追问**——每答一轮，系统从回答中抽取结构化断言，与内部材料、外发材料、访谈纪要交叉比对，发现矛盾或证据缺口就派生下一层追问，直到覆盖度矩阵达标或预算耗尽。另提供 `/expert-mode` 专家访谈闭环，把真人专家访谈纳入可审计工作流。
- **价值判据**：能否挖出真实致命缺口、内外口径是否一致、每条主张是否可溯源、跨轮口径是否自洽、覆盖度是否达标、是否可重复运行且可审计。

**为什么原创性成立**：产品对象不是"报告"而是"对抗过程"；Critic 从后台质检变成**客户付费购买的产品本体**；架构与产品自指。技术上精准对应 Lecture 3 第 19 页 **Pattern 8: Debate**（对抗式压力测试），并用攻防隔离、确定性断言引擎、覆盖度矩阵分别封死其三大失败模式（群体思维、谄媚式收敛、华丽文字压过数据）。

---

## 3. 已确认的设计决策

| 编号 | 决策 | 确认来源 |
|---|---|---|
| D1 | 赛道为具身智能/硬科技一级市场 FA，客户为创始人 + FA | founder 选择 |
| D2 | 实现载体为 Kimi Code 插件（与 `qt-spec` 同构） | founder 选择 |
| D3 | 回答来源采用**双模式可切换**：`interactive`（真人创始人作答）与 `simulated`（合成创始人仅依据证据包作答，用于全合成 demo 与回归测试，严禁编造）。**作业演示应以 simulated 跑完整自动闭环**，interactive 仅作受控检查点的人类输入 | founder 选择 + 对齐 L3 定义 |
| D4 | 保留 **Defense Coach**（唯一站客户侧），但严格隔离 | founder 选择 |
| D5 | 收敛以**覆盖度矩阵达标为主**，预算耗尽为诚实失败，且 Debate 有界轮数为硬上限 | founder 选择 + 课件第 19 页 |
| D6 | 首个 demo 采用**全合成虚构项目**（虚构具身智能公司 + 合成 BP/model/cap table/内外材料/访谈纪要/证据包），零合规风险 | founder 选择 |
| D7 | **收紧角色至 5 个**：Investor Persona 降为配置项，Attack lead 的调度职责并入 Orchestrator | founder 采纳课件第 10 页原则 |
| D8 | **交付结论显式定义**为 `READY / NEEDS_WORK / EXHAUSTED`："红队挖出致命矛盾"属于高质量的 `NEEDS_WORK` 交付，而非系统失败 | founder 采纳课件第 7、32 页原则 |
| D9 | **内外材料 + 访谈纪要三方交叉比对**：新增 `DISCLOSURE_MISMATCH` 与 `EVIDENCE_LEVEL_CONFLICT`、证据阶梯、外发一致性必过门禁、internal→external 防泄漏门禁 | founder 提出并确认 |
| D10 | **专家提问三层处理**：① 可编码的专业追问做成"专家人格"攻击模式；② 内部非公开信息由人作为 `internal_private/` 输入而非让 AI 推理；③ 真正的专家隐性知识产品化为 `/expert-mode` Human-in-the-loop 访谈闭环。**明确放弃** AI 凭公开资料冒充行业专家或编造内部技术参数 | founder 提出并确认 |

---

## 4. 编排模式组合（写进设计说明的正式表述）

**Debate (8) + Evaluator–Optimizer (4) + Parallel (2) + Supervisor–Workers (6) + Delegation (7) + Router (3)**，运行在共享状态与确定性门禁之上。

- Debate：红队与创始人回答构成有界轮数的对抗循环；
- Evaluator–Optimizer：Attacker 与 Defense Coach 分离，控制器门禁先于 Coach 启动；
- Parallel：三个攻击专家在冻结的节点快照上并行工作；
- Supervisor–Workers + Delegation：由 Orchestrator 分派并合并攻击手返回；
- Router：按矛盾/证据/假设类型把缺口路由到对应攻击手。

与 `qt`（Pipeline + Parallel + Evaluator–Optimizer + Supervisor + Delegation）的差异在于 **Debate + 树状态 + 递归追问 + 内外来源域比对**，这是架构层面的原创性依据。

---

## 5. 主工作流与状态机

```text
客户输入包 (internal/ + external/ + interview_memos/ + internal_private/ + evidence)
   │  [Intake Gate] 只读 + SHA-256 + schema + 来源域标记 + 脱敏检查
   ▼
根节点：基线追问 L1
   │
   ▼ ┌───────────── 对抗循环 attack_round（有界轮数）──────────────┐
   │ 1. Controller 按优先级选下个待攻树节点，追问指纹去重          │
   │ 2. 并行分派 3 名攻击手（各自独立上下文，仅取相关断言子集）    │
   │ 3. [Attack Gate] 去重 / 预算 / 权限 / 红线 / 防泄漏校验       │
   │ 4. 发出追问 → 收回回答 + 证据引用（interactive / simulated）  │
   │ 5. [Assertion Engine] 抽断言 → 验哈希 → 三类交叉比对          │
   │    · 内部自洽  · 内外一致  · 纪要交叉 → 更新覆盖度矩阵        │
   │ 6. 判定 PASS / WEAK / CONTRADICTION / UNSUPPORTED            │
   │    CONTRADICTION / UNSUPPORTED → 派生子节点入队               │
   │    DISCLOSURE_MISMATCH → 立即派生最高致命度节点               │
   │ 7. [Convergence Gate] 覆盖度达标? ──否──→ 回 1               │
   └──────────────────────────┬───────────────────────────────────┘
                              │ 是（tree_frozen = true）
                              ▼
   Defense Coach（隔离上下文，只读冻结树投影 + 证据索引）
                              │
                              ▼
   [Delivery Gate] 数字一致性 + 内外一致 + 防泄漏 + 哈希绑定
                              │
                              ▼
                     delivery-manifest.json
```

追问树是系统唯一真相源，不是线性阶段序列。节点字段建议包含：`node_id`、`parent_id`、`dimension`、`depth_level`、`question`、`answer`、`evidence_refs`、`assertions`、`verdict`、`severity`、`children`。

---

## 6. 收紧后的角色契约（5 个角色）

Attack lead 的调度职责并入 Orchestrator，Investor Persona 降为 rubric 配置项（由 Orchestrator 按基金风格设定攻击优先级）。

| 角色 | 输入 | 输出 | 工具/技能 | 知识源 | 权限边界 |
|---|---|---|---|---|---|
| Orchestrator（主会话 + Python 控制器，兼攻击调度） | 输入清单、追问树、覆盖度矩阵、预算 | 下一攻击节点、分派与合并、门禁判定、封存清单 | 状态机、锁、门禁 CLI、调度公式、Investor Persona rubric 配置 | `.redteam/state.json` / `tree.json` | 唯一状态写入者；不读 playbook |
| Contradiction Hunter | 断言表、内外材料与纪要原文 | 内部自洽、内外不一致、纪要交叉矛盾候选与对照 | 断言查询、矛盾规则集 | `internal/` + `external/` + `interview_memos/` + 前序回答 | 不修改材料与断言表；Attack 阶段不写 `output/` |
| Evidence Auditor | 主张 + 引用 | 证据充分性判定、证据阶梯等级、UNSUPPORTED 清单 | 哈希校验、路径与越界校验、时间有效性校验 | `evidence-index.json` | 只读输入；Attack 阶段不写 `output/` |
| Assumption Breaker | 叙事与行业口径 | 隐含假设清单、"专家人格"专业追问与攻击角度 | 结构化拆解模板、专家问题库 | 赛道/技术/竞品参考、专家问题 rubric | 不改断言表；Attack 阶段不写 `output/` |
| Defense Coach | **仅冻结树投影 + 证据索引** | `output/defense-playbook.md`、外发口径修正建议 | 补强建议与拟应答生成 | 不含攻击手内部推理、不含 `internal_private/` 原文 | **不得编造证据**，缺口必须留空标注；禁止输出内部敏感数据 |

**攻防隔离三层实现**：① 阶段锁 `tree_frozen=true` 后 Coach 才启动；② 角色写路径隔离（Attack 只写 `.redteam/rounds/<n>/`，引擎只写 `tree.json`/断言表，Coach 只写 `output/defense-playbook.md`）；③ 控制器门禁校验 `request_id` 与角色写权限，越界即 `GATE_FAIL`。

---

## 7. 确定性内核（Python 负责，LLM 不得口算或自判）

- **断言 schema**：`{subject, metric, value, period, scope, source_domain, artifact_id, speaker, role, date, verbatim_quote, source_type, source_hash, round}`。所有数字、状态词、时间点、内外口径与访谈说法归一成结构化断言。
- **七类矛盾规则**（可插拔规则集，作为 Evo 的合法改动面）：
  - `NUMERIC_CONFLICT`：同口径数值超容差（如毛利率 68% vs 62%）
  - `STATUS_CONFLICT`：状态词冲突（已签 / 在谈 / 意向 / 已交付）
  - `TEMPORAL_CONFLICT`：时间线倒挂（产能爬坡晚于融资交割日、专利申请日晚于宣称量产日）
  - `EVIDENCE_INVALID`：引用缺失 / 哈希不符 / 路径越界
  - `SCOPE_DRIFT`：口径偷换（硬件口径 vs 合并口径）
  - `DISCLOSURE_MISMATCH`：**外发宣称 vs 内部真实实质冲突**（最高致命度，立即派生追问，不等覆盖度收敛）；合理简化/按披露政策省略不判矛盾，改记 `UNVERIFIED_EXTERNAL_CLAIM`（外发宣称缺内部佐证）
  - `EVIDENCE_LEVEL_CONFLICT`：宣称的证据等级高于实有等级（对外说得像第三方背书，实际只有口述或二手转述）；访谈纪要按日期做 point-in-time 过滤，纪要不构成 L3，仅为 L2 线索或追问钩子
- **证据阶梯（Claim Ladder）**：L1 口述 → L2 内部数据 / 纪要线索 → L3 第三方可验证（可回访、合同、中标公告、检测报告、专家访谈记录）；只有能外部核验才升 L3。
- **覆盖度矩阵**：维度（技术 / 商业化 / 财务 / 团队 / 法务 / 知识产权）× 深度（L1 / L2 / L3），格子状态 `达标 / 偏弱 / 缺口 / 待核`。
  - 判定由代码完成：有断言且引用哈希存在 → L1 达标；有结构化数据且跨材料无矛盾 → L2 达标，有数据但口径不全 → 偏弱；有第三方来源且哈希绑定 → L3 达标，否则缺口；仅纪要线索 → 待核。
  - **已确认收敛判据**：全维度至少 L2，且技术、财务至少 1 项 L3；**外发一致性为必过项**（所有外发关键数字断言须在内部找到对应来源且一致）。
  - **调度公式**：控制器按 `致命度权重 × 缺口程度 × 未追问衰减` 选下一个攻击节点，再经追问指纹去重。
- **专家人格问题库**：按赛道预置专家会问的技术/商业问题（如具身智能的灵巧手自由度与良率、重复定位精度、MTBF、真机/仿真数据比例、泛化成功率统计口径、端侧算力延迟、核心部件二供、单台 BOM 与毛利拆解、验收与复购条款）。每条问题**绑定期望的内部数据字段**，找不到即判 `UNSUPPORTED` 并派生追问；只生成专业问题，不替公司编造答案。
- **追问指纹**：归一化语义指纹，防止同一问题换皮反复消耗预算。
- **重复运行确定性**：相同输入与版本下输出哈希一致。

---

## 8. 四层控制与上下文工程（对齐课件 p.26–29、p.37）

### 8.1 四层控制映射（p.29：Instructions guide; permissions restrict; hooks log; gates block）

| 层 | `RedTeam DD` 的落法 |
|---|---|
| Instructions（Role + request） | `agents/*.md` 角色契约 + 每次 dispatch 的 request schema：`request_id / node_id / dimension / depth / permitted_inputs / required_outputs`。攻击手必须绑定目标断言与预期证据类型（p.19 "claims must cite shared evidence"） |
| Permissions（Permitted action） | 输入只读 + SHA-256 前后校验；角色写路径白名单；`tree_frozen=true` 后 Coach 才获冻结树读权限；`internal_private/` 禁止自动流入外发物 |
| Hooks（Hook logs event） | 每次 dispatch、工具调用、门禁运行、worker 返回写入 `trace.jsonl`，带时间戳与 correlation ID；异常退出后由 checkpoint 修复残缺 trace |
| Gates（Controller gate） | Intake / Attack / Assertion / Convergence / Delivery Gate；失败即 `GATE_FAIL` 阻断并进入 repair |

**边界一句话**：Agent 决定"问什么、怎么攻击、怎么补强"；Python 决定"能不能发问、算不算达标、能不能交付"。

### 8.2 四类记忆与上下文裁剪（p.28）

- **Working context**：每名攻击手只拿「当前节点 + 本维度断言子集 + 相关材料片段 + 角色契约」，**不加载整棵追问树**，避免上下文膨胀与前几轮措辞锚定。
- **Durable Project State**：`.redteam/state.json` + `tree.json`，唯一真相源，含 revision、预算、节点与判定。
- **Saved Evidence / Episodic Memory**：`.redteam/rounds/`、断言表、`evidence-index.json`、`trace.jsonl`、`output/`。
- **Procedural Memory**：`skills/`、`agents/`、`references/`，版本化，只经 Evo 发布更新。
- **Defense Coach 投影视图**：只读冻结树的缺口清单 + 矛盾对照 + 覆盖度矩阵，不读攻击手内部推理、不读 `internal_private/` 原文。

### 8.3 实现路线与 Evo 证据纪律

- **实现路线（p.26）**：选择 **Extend a host（Kimi plugin）**，理由：不需要自定义 UI、规模在单项目内，精力应放在 harness 与门禁；引用"Move down the stack only when custom UI, or scale outweighs build cost"。
- **Evo 证据纪律（p.37）**：单元测试只能证明代码正确，**不能证明 prompt/role 改动带来行为改进**；角色或 rubric 改动必须有 held-out 合成 case 的行为评估证据（漏检率、误报率、轮数、预算消耗），不得对 held-out 反复调参、不得编造对比指标。
- **预算检查边界（p.31）**：预算在每次 controller transition 检查，不抢占已在执行中的模型调用，in-flight call 跑完后在下一 transition 拦截。

---

## 9. 状态、预算、恢复、交付与 Evo

- **检查点**：`.redteam/state.json` + `tree.json` + `trace.jsonl` + `controller.lock`，单写者 + `expected_revision` + `write temp → fsync → os.replace`；事件序列含 `DISPATCH / RETURN / GATE_PASS / GATE_FAIL / DECISION / PAUSE / RESUME / DELIVER`。
- **恢复四锚**：`state_revision`、树与断言哈希、`evidence-index` 哈希、不可变 `package_version`；五分类 `Verified / Pending / Running / Missing / Inconsistent`；过期轮次报告进 `.redteam/quarantine/`。
- **预算四类**：`max_attack_rounds`、`max_nodes`、`max_elapsed_seconds`、`max_retries_per_node`。
- **两种终点严格区分**：覆盖度达标 → `COMPLETED`（结论 `READY` 或 `NEEDS_WORK`）；预算耗尽且仍有缺口 → `EXHAUSTED`（诚实记录未解决缺口，绝不冒充完成）。
- **交付物**：`interrogation-tree.json`（可回放追问树）、`redteam-report.md`（按致命度排序的缺口 + 矛盾对照表 + 覆盖度矩阵）、`defense-playbook.md`、`evidence-index.json`、`delivery-manifest.json`（绑定输入、版本、检查、评审与结论）。
- **Evo**：捕获真实路演漏检问题与 mentor 批注 → 区分一次性项目修复与可复用系统弱点 → 每轮 ≤3 文件改动（攻击模板 / 矛盾规则 / 覆盖度权重 / 角色 rubric），固定面为交付验收标准、攻防隔离边界与 founder 审批权 → 在同一组 held-out 合成 case 上评估 baseline vs candidate → 独立复核 + founder 人工批准 + 版本归档与回滚。
- **硬边界**：不自动联系投资人、不代创始人作答、不编造证据、不给法律或投资建议、不承诺融资结果；**明确放弃 AI 凭公开资料冒充行业专家或编造内部技术参数**；攻击强度由覆盖度矩阵与预算硬控。

---

## 10. 待 Kimi Code 思考并给出方案的开放问题（重点）

### Q1：Firm Engine 的仓库位置与最终 ZIP 交付结构如何兼容？

这是本次讨论刻意留给你规划的开放问题，请结合课程材料给出可执行方案。

**约束条件**：

1. 课件第 40、42、45 页的示范结构是双工作区：
   - `~/.kimi-code`（Firm Engine），插件源码放在 `~/.kimi-code/plugins/managed/<id>/`，含 `kimi.plugin.json`、`commands/`、`skills/`、`agents/`、`references/`、`scripts/` & `runtime/`、`tests/`；注册在 `~/.kimi-code/plugins/installed.json`，通过 `/reload` 与 `/plugins info <id>` 生效。
   - client project 放在 `~/aic/<case>/`（如 `~/aic/rtdemo/`），运行 `/<id>:start`，其 `.redteam/` 运行时状态与日志 ignore 不提交。
   - 第 45 页要求 `.gitignore` 先设好：跟踪插件源码、测试、spec、reviewed docs 与合成数据；ignore `config.toml`、`mcp.json`、credentials、`.qt/`、sessions、logs、caches、临时文件。
2. FinalProject.pdf 第 3 条要求提交**单个 ZIP**（`studentID-aic.zip`），包含本地项目文件夹的全部交付物与**完整 `.git/` 历史**，且所有文件与历史必须可在无远端仓库权限下审阅；不得含凭据、私有客户数据或其他秘密；需有贯穿开发的 meaningful commits。
3. **附加冲突**：第 45 页要求 ignore logs，而作业要求提供"evidence of verification, updates, and recovery"。需明确区分"运行时临时日志（ignore）"与"已封存的验证证据（track，如精选 trace 片段、恢复前后检查点、Evo diff 与评估记录）"。
4. 矛盾点：如果插件直接开发在 `~/.kimi-code/plugins/managed/<id>/`、demo 运行在项目目录 `~/aic/<case>/`，两者分散在 home 下不同位置，无法自然打成一个含完整 `.git/` 的 ZIP；而若把插件目录整个搬进提交目录，又可能破坏 Kimi Code 的插件加载路径与 `/reload` 验证。

**希望 Kimi Code 思考并回答**：

- 推荐的项目目录布局是什么？如何做到"开发/运行/验证路径真实可用"与"单一可提交 Git 仓库 + 完整历史"同时成立？
- 是否采用「单一 Git 仓库内以 `firm/`（插件源）+ `demo/`（合成 client project）+ `docs/` + `tests/` 组织，再在 `~/.kimi-code/plugins/managed/` 用符号链接或同步脚本挂载」？该方案在 Windows 权限、`/reload` 与 `/plugins info` 上是否可靠？有没有更稳妥的替代（例如直接在 `~/.kimi-code` 建仓库并提交，README 说明目录映射；或提交脚本把两处历史合并导出）？
- 如何保证 `.gitignore` 既能排除凭据与运行时状态，又不会误删评分所需的验证证据？
- 给出最小可行的 commit 序列建议（覆盖决策、骨架、门禁、恢复、Evo、验证），以及打包前检查清单（含 `.git/` 完整性、无 shallow clone、无 secrets 的校验命令）。

### Q2：5 角色划分是否最简、是否仍有上下文瓶颈

第 10 页要求"只在有真实瓶颈时增加 agent"，第 17 页提示 Supervisor–Workers 的主要失败模式是"Supervisor context bottleneck from verbose worker returns"。当前方案把 Attack lead 并入 Orchestrator、Investor Persona 降为配置，形成 5 个角色。请评估该合并是否会让控制器上下文过载；若会，是否应恢复独立 Attack lead，或压缩攻击手返回结构；并逐一确认每个角色的不可替代性（尤其是 Defense Coach 是否可由 Orchestrator 的一个 skill 替代而不破坏攻防隔离）。

### Q3：原型切片顺序与验证证据清单

按"先打通主链、再补可靠性与 Evo"的原则，给出原型实现顺序，并列出每个阶段应产出哪些可被评分者复核的证据（例如测试输出、trace 片段、恢复前后对比、Evo baseline-vs-candidate 记录）。

---

## 11. 课件体检发现的问题清单（待与 Kimi Code 对话解决）

> 说明：以下 8 条是按 Lecture 3 逐节对照后发现的**矛盾、张力与 harness 薄弱点**。这些是留给你和 Kimi Code 讨论的问题，**尚未定方案**，请不要在确认前自行写入实现。可按 P1–P8 逐条对话。

### P1【高】缺独立的交付复核 / 签收环节

- **问题**：课件第 32 页 Verified Delivery 与 `qt-spec` 3.6 要求 `delivery-manifest.json` 绑定"被 Critic 验收过的精确报告哈希"。当前方案只有控制器门禁做数字一致性校验，Defense Coach 是客户侧、不是独立审计，缺少与老师"独立复核"等价的机制。
- **需回答**：在不新增常驻 agent（遵守第 10 页纪律）的前提下，如何设计交付前独立复核？例如：(A) Delivery Gate 前加一次隔离上下文的只读复核 pass + 确定性脚本，产出结构化 verdict 后再封存报告哈希；(B) 明确由 founder 签收作为等价人类复核并在 README 论证。哪个更稳、如何与 manifest 绑定？

### P2【高】Evo 评估缺 ground truth 来源

- **问题**：课件第 37 页要求行为评估证据，明确指出单元测试不足以证明 prompt/role 改进，且不得编造对比指标。但要算漏检率、误报率，必须先有"预埋缺陷清单"，否则评估无锚点。
- **需回答**：合成 demo 与 held-out case 如何自带可机读标签（如 `ground_truth.yaml` 列出故意埋入的矛盾类型、数量与位置）？评估脚本如何对照标签计算漏检率、误报率、轮数、预算消耗？如何防止对 held-out case 反复调参造成污染？

### P3【中】缺试验日志与多重检验透明

- **问题**：课件第 31 页与 `qt-spec` 3.5 要求区分操作重试（operational retries）与研究试验（research trials），所有不同追问规格记入 `trials`。对抗循环天然会换角度反复问同一议题，本质就是多重检验。
- **需回答**：`trials.jsonl` 的字段设计、与追问树节点的对应关系、预算统计如何同时报"已试规格数"，以及如何在 `redteam-report.md` 中披露完整试验历史。

### P4【中】冲突仲裁路径未定义

- **问题**：两名攻击手对同一节点给出相互冲突的判定，或两条攻击线的子节点指向同一事实时，目前没有合并规则，可能静默丢失结论或重复追问、消耗预算。
- **需回答**：是否设 `Arbitration Gate`？确定性规则优先无法裁决时如何处理（两节点并存标 `CONFLICTED` 交由 founder 在检查点裁决，还是其他方式）？如何避免自动合并掩盖分歧？

### P5【低】覆盖度矩阵"刷格子"风险

- **问题**：攻击手可能只挑容易 `PASS` 的问题把矩阵填满，导致覆盖度达标却没有挖出真实致命缺口，压力测试流于形式。
- **需回答**：是否给每个格子加"已用攻击轮数下限"与"最高证据要求"？`EVIDENCE_LEVEL_CONFLICT` 如何对降级断言强制降级，使达标真正代表压力测试到位？

### P6【口径张力】Defense Coach 的不可替代性

- **问题**：课件第 10 页要求"只在有真实瓶颈时增加 agent"。5 个角色中 Defense Coach 只运行一次、只写一份 playbook，最容易被质疑为可合并进 Orchestrator 的一个 skill。
- **需回答**："上下文隔离本身即瓶颈"（并入 Orchestrator 会看见攻击手内部推理，隔离失效）这一论证是否成立？若成立如何写进设计说明；若不成立，给出更简方案。

### P7【口径张力】L3 自动闭环 vs interactive 逐轮人工作答

- **问题**：课件第 4–5 页 L3 定义是"Human: task & decision; System runs loop"。如果演示靠创始人一轮一轮回答，会被视为退回 L1–L2"人驱动每一步"。
- **需回答**：如何把 `interactive` 严格限定为"受控检查点的人类输入"，并确保演示与回归测试默认以 `simulated` 跑完整自动闭环？两种模式如何在 state 与 manifest 中明确标记？

### P8【真实冲突】ignore logs vs 保留验证证据

- **问题**：课件第 45 页要求 ignore logs，而 FinalProject.pdf 第 3 条要求提交"evidence of verification, updates, and recovery"。全量 ignore 会把评分证据一起删掉。
- **需回答**：`.gitignore` 与封存证据目录的具体划分方案——如何保证凭据、运行时临时日志、缓存不进 ZIP，同时精选 trace 片段、恢复前后检查点、Evo diff 与评估记录可被评分者复核？

---

## 12. 给 Kimi Code 的执行提示

- 请先就第 10 节 Q1 与第 11 节 P1、P2 给出方案并等待 founder 确认，再进入实现规划。
- 规划阶段可参考课件第 46 页的做法（先出 plan、逐条澄清关键设计选择、审阅后落 `task.md`）。
- 所有数值计算、门禁与状态推进必须落在 Python；Markdown 只承载角色契约、rubric 与报告 prose。
- 全程使用合成数据，不得引入真实 BP、cap table、客户名单或任何凭据。
