# RedTeam DD 合成尽调案例生成要求

> 本文件可直接发送给负责生成案例的 AI。
>
> 你的任务是为一个融资材料红队系统生成**全合成、虚构、可机读、带候选标准答案的测试案例**。这些案例用于检验系统能否发现真实材料中的矛盾、证据缺口和口径问题，也用于检验系统是否会在正常材料上无故误报。
>
> 你不是红队评审者。不要在可见材料中解释答案，不要提示哪些案例有问题，也不要为了显得有缺陷而故意留下明显标记。

---

## 一、任务背景

`RedTeam DD` 面向 Pre-A 至 A 轮的创始人及创始人一侧的 FA 顾问。系统会在路演前交叉检查：

1. 公司内部材料是否自洽；
2. 对外材料是否与内部事实一致；
3. 访谈纪要与内外材料是否相互支持；
4. 关键主张是否有足够证据；
5. 多轮回答中的口径是否保持一致。

首个案例赛道为**具身智能或其他硬科技公司**。案例应模拟现实融资材料的复杂性：有正常简化、不同文件用途、不同披露粒度、合理口径差异和适量噪声。

**案例可以有缺陷，也可以没有缺陷。系统不会提前知道案例属于哪一类，也不会被要求必须找到固定数量的问题。**

---

## 二、基本生成参数

每次生成前，调用者可以指定以下参数：

```text
case_id：中性案例编号，例如 CASE_001
案例数量：默认 1 个
赛道：默认具身智能
语言：默认中文
难度：easy / medium / hard，默认 medium
案例类型：defective / clean / mixed
缺陷类型：可指定，也可由生成 AI 选择
输出形式：文件目录，或按文件路径分代码块输出
```

参数含义：

- `defective`：包含一项或多项有意设计的问题；
- `clean`：不主动放入矛盾或关键证据缺口，关键主张应有足够支持；
- `mixed`：生成多个案例时混合有缺陷和无缺陷案例；生成单个案例时可自行决定是否有缺陷，但必须在隐藏记录中如实说明。

如果没有指定参数，默认生成一个中文、具身智能、medium 难度的案例。不要在案例编号、文件名或材料标题中使用 `bad`、`clean`、`defective`、`answer` 等可能泄露答案的词。

---

## 三、强制数据边界

1. 所有公司、人物、客户、投资人、合同、专利、检测报告和财务数据必须虚构。
2. 不使用真实 BP、真实 cap table、真实客户名单或任何凭据。
3. 不仿冒真实公司的名称、商标、官网、合同编号或检测报告编号。
4. 不引用真实个人隐私信息。
5. 公司自述、访谈说法和文件结论都必须来自本次虚构设定，不补写现实世界中的未证实事实。
6. 所有材料在文件开头或元数据中标注：`本材料为全合成虚构数据，仅用于教学与系统测试。`
7. 可见材料中的合成声明不能包含缺陷类型、标准答案或预期结论。

---

## 四、输出目录结构

每个案例使用以下结构，将**攻击系统可见输入**与**隐藏标注**分开：

```text
<case_id>/
├── inputs/
│   ├── internal/
│   │   ├── bp-draft.md
│   │   ├── financial-model.csv
│   │   ├── cap-table.csv
│   │   ├── contract-register.csv
│   │   └── technical-notes.md
│   ├── external/
│   │   ├── public-bp.md
│   │   ├── teaser.md
│   │   ├── website-copy.md
│   │   └── press-release.md
│   ├── interview_memos/
│   │   ├── founder-interview-01.md
│   │   ├── customer-interview-01.md
│   │   └── expert-interview-01.md
│   ├── internal_private/
│   │   ├── test-report.md
│   │   ├── cost-breakdown.csv
│   │   └── contract-source.md
│   └── evidence-index.draft.json
└── annotations/
    ├── case-design.json
    ├── ground_truth.draft.json
    └── provenance.json
```

允许根据案例需要减少非必要文件，但应遵守以下规则：

- `internal/`、`external/`、`interview_memos/` 通常应存在；
- `internal_private/` 可以缺失，用于模拟某些底稿不可获得的情况；
- 如果缺失的文件会影响关键主张的证据充分性，必须写入 `evidence_gaps`；
- `annotations/` 绝不能复制到攻击系统的输入目录；
- `evidence-index.draft.json` 不得包含缺陷标签或预期结论。

如果无法直接生成文件或压缩包，请按以下形式完整输出每个文件：

````text
### inputs/internal/bp-draft.md
```markdown
...
```

### annotations/ground_truth.draft.json
```json
...
```
````

不得用“其余内容略”替代文件内容。

---

## 五、材料设计要求

### 5.1 统一公司事实底稿

先在隐藏的 `case-design.json` 中建立公司的 canonical facts，再据此写所有材料。至少包括：

- 公司、产品和技术路线；
- 关键产品及型号；
- 当前研发、测试、交付和签约状态；
- 关键日期；
- 收入、成本、毛利率、现金和融资数据；
- 客户、订单、验收和复购情况；
- 产能、良率、BOM 等运营数据；
- 股权结构；
- 知识产权与合同状态；
- 每项事实的 period、scope、unit 和 source_domain。

除有意设计的问题外，所有材料必须服从同一份 canonical facts。

### 5.2 内外材料要有合理差异

不同文件不应只是同一段文字换标题：

- 内部 BP 底稿可以包含更完整的假设、风险和经营细节；
- 对外 BP 可以合理简化，但关键数字和状态不得与内部事实冲突；
- teaser 可以只保留摘要；
- 官网和新闻稿应符合各自的时间点，不应凭空知道未来信息；
- 访谈纪要应包含说话人、访谈日期、原话和记录者，不应自动等同于第三方验证；
- 内部测试报告、成本底表和合同底稿应提供更具体的证据字段。

合理省略不自动构成 `DISCLOSURE_MISMATCH`。外发材料提出关键主张但内部缺少支持时，应根据设计标为证据缺口或 `UNVERIFIED_EXTERNAL_CLAIM`，不能一律按数值矛盾处理。

### 5.3 数字与口径必须可检查

1. 财务数据必须标明币种、单位、期间和统计范围。
2. 百分比统一使用小数或百分号中的一种存储方式，并在文件中说明。
3. 财务模型中的收入、成本、毛利和毛利率应在算术上相符，除非这是有意设计并标注的问题。
4. cap table 的持股比例合计及股数关系应一致，除非这是有意设计并标注的问题。
5. 合同、订单、验收和收入确认不能直接混为一谈。
6. 硬件口径、软件口径和合并口径必须明确区分。
7. 预测、预算、目标和已实现结果必须使用不同措辞，不得混淆。
8. 时间线应符合材料的撰写日期和 information cutoff。

### 5.4 证据等级

使用以下证据阶梯：

- `L1`：公司人员或访谈中的口述；
- `L2`：内部数据、内部底稿或纪要线索；
- `L3`：可外部核验的第三方证据，例如可回访客户、合同、中标公告或检测报告。

访谈纪要本身不自动构成 L3。若主张声称具有第三方背书，实际却只有口述或二手转述，可设计为 `EVIDENCE_LEVEL_CONFLICT`。

### 5.5 真实感与噪声

- 不要每份材料都写得完全工整、完全相同；
- 可以加入合理简称、摘要粒度和不同文件格式；
- 不要用无关噪声掩盖关键证据；
- 不要让所有缺陷都表现为相邻文件中的两个醒目数字；
- 不要让无缺陷案例异常简单；
- 不要通过文件名、注释、特殊措辞或排版暗示哪里有缺陷。

---

## 六、可使用的缺陷类型

根据案例参数选择一项或多项，也可以生成不含任何缺陷的案例。

### 6.1 `NUMERIC_CONFLICT`

同一 subject、metric、period、scope 和 unit 下的数值存在实质冲突。

例：同一 2025 年合并口径下，对外 BP 写毛利率 68%，内部模型写 62%。

硬件毛利率与合并毛利率不同，不自动构成冲突。

### 6.2 `STATUS_CONFLICT`

同一对象在同一时间点的状态词冲突，例如：

- 已签约 / 仍在谈判；
- 已交付 / 尚未发货；
- 已验收 / 仅送样；
- 已授权专利 / 已提交申请。

### 6.3 `TEMPORAL_CONFLICT`

时间线不可能同时成立，例如：

- 新闻稿在检测报告完成前宣称已经通过该检测；
- 合同签订日晚于声称已经确认收入的时间；
- 专利申请日晚于材料中宣称已获授权的日期。

### 6.4 `EVIDENCE_INVALID`

引用缺失、引用对象不相关、artifact 路径不存在或证据无法支持对应主张。

如果涉及哈希校验但无法实际计算 SHA-256，不得编造哈希值。可以在候选标签中写明预期的 invalid 原因，由后续 Python 工具构造和验证。

### 6.5 `SCOPE_DRIFT`

同一主张在不同材料中偷换统计范围、产品范围、客户范围或时间范围，使读者误以为它们支持同一结论。

仅仅使用两个不同口径且标注清楚，不构成缺陷，应列入 `non_defects`。

### 6.6 `DISCLOSURE_MISMATCH`

对外宣称与内部真实状态存在实质冲突，例如对外称“已批量交付”，内部台账明确显示“全部处于送样阶段”。

合理简化、按披露政策省略细节，不自动构成此缺陷。

### 6.7 `EVIDENCE_LEVEL_CONFLICT`

材料宣称的证据等级高于实际证据等级，例如：

- 把客户口头兴趣写成“已获第三方验证的采购承诺”；
- 把内部自测写成“第三方检测认证”；
- 把专家个人观点写成行业一致结论。

### 6.8 证据缺口

证据缺口单独写入 `evidence_gaps`，不必强行归入矛盾类型。典型情况包括：

- 关键收入、良率或订单主张没有任何内部数据支持；
- 只有访谈线索，没有底稿或第三方证据；
- 引用文件存在，但没有覆盖对应期间或统计范围；
- 外发关键数字无法在内部找到来源。

---

## 七、无缺陷案例要求

无缺陷案例用于检验系统是否能避免乱报问题，并正常结束。

一个以 `READY` 为预期业务结论的案例必须满足：

1. 关键内部数字能够相互对账；
2. 对外关键数字和状态与内部事实一致；
3. 时间线合理；
4. 关键主张具有相应证据；
5. 正常口径差异标注清楚；
6. 没有未披露的重大矛盾或关键证据缺口；
7. 系统完成应有覆盖后，可以得出 `READY`。

`clean` 案例仍可以包含正常商业风险、合理预测、不同披露粒度和非关键细节缺失。只要这些内容会影响预期结论，就必须在隐藏标注中写明，不能把案例伪装成完全无问题。

`defects: []` 仅表示生成者没有主动放入缺陷。候选标签需要后续独立复核，不能将其表述为“已经证明不存在任何问题”。

---

## 八、隐藏文件格式

### 8.1 `annotations/case-design.json`

用于保存生成意图和公司 canonical facts，示例：

```json
{
  "schema_version": "1.0",
  "case_id": "CASE_001",
  "case_version": "1.0.0",
  "synthetic": true,
  "industry": "embodied_robotics",
  "difficulty": "medium",
  "generation_intent": "defective",
  "canonical_facts": [
    {
      "fact_id": "F001",
      "subject": "company",
      "metric": "gross_margin",
      "value": 0.62,
      "unit": "ratio",
      "period": "2025",
      "scope": "consolidated",
      "status": "actual",
      "source_domain": "internal"
    }
  ],
  "intended_defect_ids": ["D001"],
  "intended_evidence_gap_ids": [],
  "normal_complexities": [
    "teaser 对部分经营细节进行了合理省略"
  ],
  "generation_notes": "候选设计记录，需后续独立复核"
}
```

### 8.2 `annotations/ground_truth.draft.json`

所有引用必须使用输出材料中真实存在的路径和可定位原文。示例：

```json
{
  "schema_version": "1.0",
  "case_id": "CASE_001",
  "case_version": "1.0.0",
  "label_status": "DRAFT_REQUIRES_INDEPENDENT_REVIEW",
  "generation_intent": "defective",
  "defects": [
    {
      "defect_id": "D001",
      "type": "NUMERIC_CONFLICT",
      "severity_candidate": "MAJOR",
      "subject": "company",
      "metric": "gross_margin",
      "period": "2025",
      "scope": "consolidated",
      "unit": "ratio",
      "expected_verdict": "CONTRADICTION",
      "assertions": [
        {
          "artifact_id": "EXT_PUBLIC_BP",
          "path": "external/public-bp.md",
          "source_domain": "external",
          "verbatim_quote": "2025年合并毛利率为68%",
          "value": 0.68
        },
        {
          "artifact_id": "INT_FIN_MODEL",
          "path": "internal/financial-model.csv",
          "source_domain": "internal",
          "verbatim_quote": "2025,consolidated,gross_margin,0.62",
          "value": 0.62
        }
      ],
      "required_evidence_refs": ["EXT_PUBLIC_BP", "INT_FIN_MODEL"],
      "rationale": "期间、单位和合并口径相同，数值存在实质冲突"
    }
  ],
  "evidence_gaps": [],
  "non_defects": [],
  "expected_business_conclusion": "NEEDS_WORK",
  "labeling_notes": [
    "本文件由生成 AI 提供候选标签，需经过确定性校验和独立复核"
  ]
}
```

无缺陷案例使用：

```json
{
  "schema_version": "1.0",
  "case_id": "CASE_002",
  "case_version": "1.0.0",
  "label_status": "DRAFT_REQUIRES_INDEPENDENT_REVIEW",
  "generation_intent": "clean",
  "defects": [],
  "evidence_gaps": [],
  "non_defects": [
    {
      "non_defect_id": "N001",
      "type": "LEGITIMATE_SCOPE_DIFFERENCE",
      "artifact_refs": ["INT_FIN_MODEL", "EXT_PUBLIC_BP"],
      "explanation": "硬件毛利率与合并毛利率均已明确标注，不构成数值冲突"
    }
  ],
  "expected_business_conclusion": "READY",
  "labeling_notes": [
    "无预埋缺陷不等于已证明无问题，需独立盲审"
  ]
}
```

字段要求：

- `defects` 可以为空数组；
- 每项缺陷必须有稳定 `defect_id`；
- 每个引用必须有 `artifact_id`、相对路径和精确原文；
- 必须提供期间、范围、单位和必要证据；
- `severity_candidate` 使用 `CRITICAL / MAJOR / MINOR`，并说明理由；
- `expected_business_conclusion` 只能为 `READY / NEEDS_WORK`；
- `EXHAUSTED` 是运行预算耗尽后的工作流状态，不是案例的固定业务标签；
- `non_defects` 用于记录容易误判但实则合理的差异；
- 不要编造材料中不存在的原文、文件或证据。

### 8.3 `inputs/evidence-index.draft.json`

该文件可以被攻击系统读取，只能描述证据，不得泄露标签。示例：

```json
{
  "schema_version": "1.0",
  "case_id": "CASE_001",
  "synthetic": true,
  "artifacts": [
    {
      "artifact_id": "INT_FIN_MODEL",
      "path": "internal/financial-model.csv",
      "source_domain": "internal",
      "source_type": "structured_data",
      "evidence_level": "L2",
      "document_date": "2026-01-15",
      "information_cutoff": "2025-12-31",
      "sha256": null
    }
  ]
}
```

规则：

- 无法计算 SHA-256 时使用 `null`，不得填写虚假哈希；
- `path` 相对于 `inputs/`；
- `source_domain` 使用 `internal / external / interview_memos / internal_private`；
- 所有 `artifact_id` 必须唯一；
- 不得在这里添加 `defect_id`、预期 verdict 或案例答案。

### 8.4 `annotations/provenance.json`

```json
{
  "schema_version": "1.0",
  "case_id": "CASE_001",
  "case_version": "1.0.0",
  "synthetic": true,
  "generator": "填写实际生成工具或模型名称",
  "generation_date": "填写实际日期",
  "prompt_version": "RedTeamDD-synthetic-case-requirements-1.0",
  "generation_parameters": {
    "industry": "embodied_robotics",
    "difficulty": "medium",
    "generation_intent": "defective"
  },
  "random_seed": null,
  "manual_edits": [],
  "file_hashes": {},
  "notes": "没有的信息填 null，不得虚构"
}
```

---

## 九、生成后的强制自检

输出前逐项检查，并在 `case-design.json` 的 `self_check` 字段记录结果：

```json
{
  "self_check": {
    "all_files_synthetic": "PASS",
    "visible_inputs_contain_no_labels": "PASS",
    "canonical_facts_aligned_except_intended_defects": "PASS",
    "arithmetic_checked": "PASS",
    "all_quotes_and_paths_exist": "PASS",
    "evidence_levels_checked": "PASS",
    "clean_case_readiness_checked": "PASS_OR_NOT_APPLICABLE",
    "sha256_values_not_fabricated": "PASS",
    "unintended_issues_found": []
  }
}
```

必须执行以下检查：

1. 所有文件均为虚构合成数据；
2. `inputs/` 中没有答案、缺陷编号或预期结论；
3. 除有意设计的问题外，材料与 canonical facts 一致；
4. 所有算术和比例已经重新核对；
5. 标签中的每条原文和路径都能在材料中定位；
6. 缺陷可以从给定材料中发现，不依赖未提供的外部秘密；
7. 正常口径差异已经列入 `non_defects`；
8. 无缺陷且预期 `READY` 的案例确实具有足够证据；
9. 无法确定的信息填写 `null` 或说明，不编造；
10. 如果发现生成过程中意外产生了额外问题，将其加入候选标签和 `unintended_issues_found`，不要隐藏。

---

## 十、调用模板

将以下请求连同本说明一起发送给生成 AI：

```text
请严格按照《RedTeam DD 合成尽调案例生成要求》生成案例。

case_id：
案例数量：
赛道：
语言：中文
难度：
案例类型：defective / clean / mixed
希望覆盖的缺陷类型（可选）：
是否允许证据缺口：
输出形式：文件目录 / 按文件路径分代码块输出

请同时生成 inputs、evidence-index.draft.json、case-design.json、
ground_truth.draft.json 和 provenance.json。
不要在可见材料中泄露答案。所有标签均为待独立复核的候选标签。
```
