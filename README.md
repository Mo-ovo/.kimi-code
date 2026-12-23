# RedTeam DD — AI-Native Adversarial Due Diligence

- **Founder / product owner:** 岳鑫
- **Student ID:** 24300660023
- **GitHub:** https://github.com/Mo-ovo/.kimi-code
- **Active plugin release:** `redteam-dd 0.8.1`
- **Product:** 为 Pre-A 至 A 轮创始人及创始人一侧的 FA 提供路演前红队压力测试，检查内部自洽、对外披露一致性、访谈线索和证据充分性。

## 客户、产品与服务

客户提交内部材料、外发材料、访谈纪要和可选的内部私密证据。系统通过有预算上限的多轮追问，生成可追溯的矛盾、证据缺口和隐含假设，并由独立 Reviewer 审核。

客户获得：

- 可回放的追问树；
- 按证据和严重度整理的红队报告；
- 隔离生成的答辩建议；
- 证据索引、完整试验记录和恢复记录；
- 绑定输入、插件版本、独立复核和 founder 签收的交付清单。

质量判据：发现是否由证据支持、正常口径差异是否被误报、所有攻击规格是否留痕、覆盖是否经过复核、失败是否诚实记录，以及系统能否通过 Evo 证据改进。

系统不自动联系专家或投资人、不编造证据、不承诺融资结果，也不替创始人作最终决定。

## 环境与依赖

- Windows 10/11（当前验证环境）
- Python 3.14.6
- Git 2.56.0.windows.4
- Kimi Code CLI 2.10.1
- Kimi Code 自定义插件支持
- Python 第三方包：无；运行与测试使用 Python 标准库

## 安装与插件验证

在仓库根目录执行：

```bash
python tools/deploy_plugin.py --install
python tools/deploy_plugin.py --check
```

该工具把 `firm/redteam-dd/` 单向部署到 `$KIMI_CODE_HOME/plugins/managed/redteam-dd/`，更新 `plugins/installed.json`，并比较源码与安装副本哈希。默认使用 `KIMI_CODE_HOME`；未设置时使用 `~/.kimi-code`。

随后在 Kimi Code 的交互界面执行：

```text
/plugins reload
/plugins info redteam-dd
```

预期状态为 `enabled`、`state: ok`。当前验证环境使用 `D:\kimi-code` 作为 `KIMI_CODE_HOME`。

## 运行示例

### 可重复交付 replay

在新终端中：

```bash
cd "D:\windows\Lenovo\大三上\DSPF\finalPJ\demo\verified-replay-case"
kimi
```

然后在 Kimi 中输入：

```text
/redteam-dd:start replay
```

replay 使用封存的 worker 输出运行同一套 Python 门禁，并生成 `output/redteam-report.md`、`output/defense-playbook.md` 和 `output/delivery-manifest.json`。其中 founder approval 明确标记为 `SYNTHETIC_FIXTURE`，用于确定性验证。

### 真实 agent 闭环

从一个未运行过的合成案例开始：

```bash
cp -R firm/redteam-dd/tests/fixtures/verified-case temp/demo-live
cd temp/demo-live
kimi
```

执行：

```text
/redteam-dd:start live
```

控制器依次协调三名攻击专家、fresh Reviewer、Defense Coach 和最终交付 Reviewer。真人检查点或 founder 签收前，流程会暂停并显示所需文件，不会由 AI 代答或代批。

### 真人与专家流程

- `/redteam-dd:start respond`：在 interactive 检查点提交创始人写好的回答。
- `/redteam-dd:start approve`：在最终独立复核通过后记录 founder 的明确批准。
- `/redteam-dd:expert-mode`：生成真人专家访谈 brief 或纳入访谈纪要。
- `/redteam-dd:recover`：核对状态、worker、工件、输入和插件版本，不自动恢复终态。

## 测试与复核

```bash
python -m unittest discover -s firm/redteam-dd/tests -v
python -m unittest evaluation/baseline/test_numeric_baseline.py -v
python -m unittest evaluation/evo/test_evo_governance.py -v
python -m unittest evaluation/packaging/test_package_submission.py -v
python tools/validate_cases.py evaluation/dev
python tools/validate_cases.py evaluation/held-out
```

当前证据记录：73 项活动回归测试、3 项归档 baseline 测试和 4 项 Evo 治理测试通过。完整自检还可通过 `/redteam-dd:start self-check` 执行。

## 文件导览

```text
firm/redteam-dd/           当前插件源码、角色、skills、Python runtime 与测试
demo/                      全合成 replay、live、interactive、专家和恢复示例
docs/architecture.md       带注释的团队与工作流图、角色权限和控制边界
docs/course-alignment.md   课程要求与实际证据对照
evaluation/dev/            6 个开发案例及候选标签
evaluation/held-out/       4 个已完成评估的保留案例及标签
evaluation/releases/       0.7.1 与 0.8.0 的完整插件归档
evaluation/baseline/       只针对归档 baseline 的回归测试
evaluation/evo/            Evo 治理测试
evidence/                  精选测试、角色、恢复、交付和 Evo 证据
tools/                     部署、案例校验、行为评估、证据捕获与版本工具
FinalProject.pdf           课程最终作业要求
3_long_workflows.pdf       Lecture 3 课件
qt-spec.md                 课程 QT 参考规范
RedTeamDD_讨论结论与待确认问题.md
RedTeamDD_生成AI合成案例要求.md
```

`.redteam/`、缓存、临时文件、运行日志和凭据不进入 Git。`evidence/` 只包含经过筛选、与评分要求相关的封存证据。

## Evo 与版本验证

本轮 Evo 将原始材料中的中文百分比毛利率识别加入确定性规则，并合并同事实重复冲突。baseline `0.7.1` 与 candidate `0.8.0` 在相同开发集和 held-out 上比较，漏检率均由 `100%` 降为 `0%`，误报率保持 `0%`，无新增 unmatched findings。

最终 `0.8.1` 仅固定跨平台 LF 换行、发布打包和提交验证，不改变该 Evo 行为。

关键记录：

- `evidence/evo/candidate-evaluation.json`
- `evidence/evo/candidate-final.diff`
- `evidence/evo/independent-review.json`：第一次 `REVISE`
- `evidence/evo/independent-review-v2.json`：证据修复后的 fresh `ACCEPT`
- `evidence/evo/adoption.json`：founder 批准采用
- `evidence/evo/rollback-after-adopt.json`：隔离回滚验证
- `evidence/evo/old-run-version-blocked.json`：旧项目版本阻断

## 最终 ZIP

最终提交文件名为：

```text
24300660023-aic.zip
```

ZIP 必须包含当前项目全部交付物和完整隐藏 `.git/`。GitHub 的 Download ZIP 与 `git archive` 不满足这一要求。打包前提交全部变更，并检查 `git fsck --full`、`git rev-parse --is-shallow-repository`、完整历史和秘密文件。
