# BugMaster 工程实施进度矩阵

**更新日期：** 2026-12-02
**当前状态：** PR #22（W1-03）已于 2026-12-02 合并到 main，合并提交 `bdfdacf`。PR #22 的 GitHub Actions #147 通过：732 项单测（4 项跳过）、134 项契约测试、1 项安全测试；行覆盖 3578/3584（99.83%），分支覆盖 1328/1332（99.70%）。PR #22 的代码扫描有精确 head 回执且无可执行发现；其聚焦安全扫描回执未绑定 SHA，PR #21 最终 head `858d605` 的扫描回执也未核实。W0-02 运行时代码提交为 `e3f86cc826ce6267164e5656e6b909860ea60fd3`，验证记录和 PR 状态已推送到 `origin/develop`。个人仓库 PR [#23](https://github.com/naodeng/bugmaster/pull/23) 已指向 `main`，等待 CI 与项目所有者手动审阅/合并；未启用自动合并。W0-02 修复 Oracle v1 字段、Candidate 身份/目标/功能绑定、RFC 3339 时间与 JSON 整数语义、Session 生命周期、100% 单元覆盖门禁和跨契约字段说明；全量单测 754/754、契约 137/137、安全 1/1，行/分支覆盖均为 100%。提交级 Q15 代码审查与聚焦安全扫描均无可执行发现。CandidateStore 一项 RED 顺序偏差已披露。完整产品仍为 Release No-Go；授权网关、浏览器运行时、双宿主执行和 50 个基准场景均未完成。

## 仓库审计摘要

- 当前开发工作树：`/Users/inaodeng/.codex/worktrees/w5-scope-action-gateway/bugmaster`，活动分支 `develop`；本地与 origin/develop 已同步，origin/main 为 `bdfdacf9`。PR #23 当前开放，等待 CI 与所有者手动审阅。
- GitHub 上游：`AI-Native-QA-Lab/bugmaster`；个人项目 fork：`naodeng/bugmaster`。两者均为公开仓库，当前连接具有管理员权限。
- 仓库简介与 13 个主题标签的同步、起始提交 cef3cb5 推送到个人 fork，均为早期历史记录；PR #13 合并提交 5c640a21 是治理基线；PR #20 的文档变更不含运行时代码。当前 develop 与远端分支状态见本文件首条仓库记录。
- 当前代码来源：用户提供的 `/Users/inaodeng/Downloads/bugmaster 2/`（128 个文件）。该 v1.1 基线采用 11 个 Discovery / Validation / Reporting（发现/验证/报告）Skill ID；旧 v1.0 的 `hunt-*` 目录不导入。
- 现有实现仍是工程起点：`bugmaster_core` 已有严格表面/范围门禁与本地 OpenAPI（开放 API 描述格式）3 静态发现；没有 URL（统一资源定位符）/Browser（浏览器）动态发现或真实 API（应用程序接口）/浏览器执行闭环。
- 16 个 Patterns 属于候选规则，50 个 Benchmark 属于计划清单；不能据此声称真实验证完成。
- 本机默认 Python 为 3.9.6；仓库 CI（持续集成）指定 Python 3.12。本轮使用 Python 3.12；固定版 `jsonschema[format-nongpl]==4.26.0`（JSON Schema 验证器）和 `coverage.py`（覆盖率工具）安装在 `/private/tmp/bugmaster-provenance-test-deps`。Candidate/Finding 存储的默认校验器依赖 `jsonschema`；该依赖由仓库开发与 CI 环境安装，产品完整打包仍未完成。
- W6 文件锁使用 POSIX `fcntl`，Windows 兼容性未验证。W6 实现及其审查修正在早期提交中推送到个人 fork；该事实不代表本轮代码已推送。

## W0–W11 进度

| 工作流 | 目标 | 状态 | 验收证据 / 下一步 |
|---|---|---|---|
| W0 | 开发基线与品牌/Skill 名称统一 | W0-01 已完成；W0-02 审查/修复中 | 基线门禁已有记录；当前核对状态机、持久化权威路径与跨契约字段，详见 2026-12-02 W0-02 审查记录 |
| W1 | Scope（授权范围）、Surface（测试表面）、Feature（功能）、Oracle（预期行为判定依据）、Finding（缺陷记录）、Evidence（证据）、Journal（动作日志）数据契约 | 部分实现；W1-02（PR #16）和 W1-03（PR #21、#22）已合并；W1-01 仍待整体验收 | W1-02 完成 Scope/Action/Approval 字段绑定；W1-03 完成封闭 Schema 注册表与引用闭包校验。二者不认证来源、不授权或派发。W0-02 本轮修复 canonical Oracle v1 与 CandidateAssessment 的字段适配，并增加 SessionStore 状态迁移校验；尚未形成完整证据原件存储、可信来源适配或 Confirmed Gate。
| W2 | 11 个独立 Skill（技能包） | 本地闭包验证通过 | 11 个包均含规范 Skill/Pattern（缺陷模式）闭包且 Manifest（清单）摘要一致；Codex/Claude 干净安装和真实 Eval（评测）未验证 |
| W3 | 16 个 Bug Pattern（缺陷模式） | 候选规则 | 需适用/排除条件、Oracle（预期行为判定依据）、反例和真实对照评测 |
| W4 | 风险路由与有界自主探索 | 部分实现 | `scripts/discover_openapi.py` 可从本地 OpenAPI（开放 API 描述格式）3 JSON 输出稳定 ID 和 JSON Pointer（JSON 指针）来源清单；URL（统一资源定位符）/Browser（浏览器）发现、风险路由与动态执行仍待实现 |
| W5 | R0–R3 风险级别动作授权 | fail-closed（失败时保持阻断）；W5-01 授权来源待定 | `scripts/validate_gates.py` 的 `can_dispatch()` 对所有风险等级恒拒绝。Codex Host（宿主）调研见[真人审批边界记录](2026-11-25_W5_CODEX_HOST_APPROVAL_BOUNDARY_RESEARCH_ZH.md)：普通第三方 MCP 插件不能使用当前 `userVerification` 路由；Desktop 实际版本未核实。W1-02 的绑定一致结果不构成授权。未确定可信审批来源前不实现放行适配，也不启动依赖 W5-01 的 W5-02/W6-01 |
| W6 | Action Journal（动作日志）、Session（会话）/Checkpoint（检查点）持久化与安全恢复 | 部分实现 | 早期 PR #9 与 PR #11 已合入个人仓库 `main`；PR #11 增加待对账 Action（动作）枚举与进程崩溃验证。V-2 至 V-6 仍待核验。可信授权、事件来源真实性、预算对账和安全恢复授权未实现。 |
| W7 | Finding（缺陷记录）、跨入口去重与报告 | 部分实现：候选评估 + Oracle/Evidence 绑定 + Candidate（候选记录）/Finding（缺陷记录）元数据存储 | Candidate Assessment（候选评估）辅助函数仍只生成 `candidate`、`needs_review` 或暂定 `duplicate`。PR #14 已加入 Oracle（预期行为判定依据）来源字节、Evidence（证据）制品摘要、精确 Oracle 版本与 Action Journal（动作日志）结果引用绑定；本切片实现提交 [`1a86eea`](https://github.com/naodeng/bugmaster/commit/1a86eeabffad401df3f5e1f484c856e548a10360) 新增 Candidate（候选记录）/Finding（缺陷记录）私有本地元数据持久化、不可变修订和摘要链。以上仍不认证来源/审核人、不保存证据原件字节、不验证外部引用、不抑制规范重复项，也不解锁 `Confirmed Gate`（缺陷确认门禁）；报告、真实可信来源适配器和审核身份认证仍待实现 |
| W8 | 回归建议 | 待实现 | 只输出建议，不自动修改/提交测试代码 |
| W9 | 50 场景 Benchmark（基准评测） | 计划细化，仍未执行 | 保持 50 总数；7 个既有 API（应用程序接口）/UI（用户界面）场景映射候选正例、可信正常反证、模糊 Oracle、模型与执行矛盾、错误拒绝风险、人工反馈、跨表面去重；Manifest（清单）仍为 `planned`（计划中），需隔离 Ground Truth（真实结论）并进行 G0–G3 对照实验 |
| W10 | Codex 与 Claude Code 双宿主验证 | 工具调研与审核边界文档已细化；双宿主未验证 | 当前文档切片只提供 W10-02 一手资料比较、审核边界和选型/验收方案。W5-02、W7-02、W9-02 依赖满足前不运行同场对照；不新增 BugMaster Skill（技能包）或 Agent Runtime（智能体运行时），不记录虚构 Run ID（运行记录编号） |
| W11 | 发布治理 | 部分实施 | PR #13 已确立 Q15（逐 PR 代码扫描、R2/R3 变更增加安全扫描）与项目所有者手动确认/合并；Q16（正式发布双人授权）和供应链证据仍待落实。完整 Release（正式发布）为 No-Go（暂不发布） |

## 质量状态

| 门禁 | 当前状态 | 说明 |
|---|---|---|
| 品牌与 Skill 命名扫描 | PASS（通过） | `python3 scripts/check_branding.py`；命名契约包含 4 项 Skill ID 检查 |
| Catalog（目录）/Registry（注册表） | PASS（通过） | `python3 scripts/validate_catalog.py` |
| Benchmark Manifest（基准评测清单） | PASS（结构） | `validate_benchmark.py` 明确提示场景未执行 |
| PR #15 合并前 W7 定向单元测试 | PASS（通过，33/33 + 83/83） | `test_provenance.py` 与 `test_action_journal.py`；只代表当时两个定向测试文件 |
| W7 历史 Candidate/Finding 存储定向单元测试 | PASS（通过，83/83） | `tests/unit/test_metadata_store.py`；含校验器不可变性、身份/审核事件/证据绑定、整数归一化和本地文件系统边界 |
| W7 历史 Candidate Assessment 定向单元测试 | PASS（通过，59/59） | `tests/unit/test_candidate_assessment.py`；含规范 ID 拒绝、嵌套引用处理和审核事件绑定 |
| PR #15 合并前 W7 完整单元测试 | PASS（通过，615/615） | Python 3.12，固定测试依赖位于 `/private/tmp/bugmaster-provenance-test-deps`；不是当前 W1-02 验证 |
| PR #15 合并前 W7 Schema 契约测试 | PASS（通过，129/129） | Python 3.12 + `jsonschema[format-nongpl]==4.26.0`；包含 Candidate/Finding Schema；不是当前 W1-02 验证 |
| PR #15 合并前 W7 安全测试 | PASS（通过，1/1） | `tests/security`；不代替 Q15 源码安全扫描，也不是当前 W1-02 验证 |
| PR #15 合并前 W7 行/分支覆盖 | PASS（通过，100% / 100%） | `bugmaster_core` 与 `scripts`：3057/3057 语句、1096/1096 分支；覆盖数据 `/private/tmp/bugmaster-w7-finding-metadata-final.coverage`；不是当前 W1-02 验证 |
| 本分支发布质量门禁 | NO-GO（预期） | `quality_gate.py --mode release`：功能清单未冻结、业务覆盖未超过 60%、核心功能缺少 Happy（成功）/Negative（失败）/Edge（边界）场景的执行证据；不是本切片测试失败 |
| PR #13 合并前验证（历史） | PASS | 准确 head `d6602dd`：单元 488/488、契约 96/96、安全测试 1/1、行/分支覆盖 2384/2384 与 880/880；Actions Run `45019266106` 全部通过。这些结果不包含当前 W7 改动 |
| PR #13 Q15 代码/安全扫描（历史） | PASS | PR 描述记录的 Codex 代码复扫与安全复核针对 `d6602dd`；属于 AI（人工智能）扫描结果，不代表独立真人安全复核，也不覆盖当前 W7 改动 |
| PR #14 GitHub 拉取请求 / GitHub Actions（自动化检查） | PASS（通过，已合并） | [PR #14](https://github.com/naodeng/bugmaster/pull/14)；[运行 #116](https://github.com/naodeng/bugmaster/actions/runs/45107658770) 单元、契约、安全、覆盖率、目录、基准清单结构与品牌校验全部成功；合并提交 `e594946ca4d823c044897c000c1975a7301631c7` |
| PR #14 Q15 Codex 代码扫描/安全复核 | PASS（历史） | 扫描针对 PR #14；静态 AI（人工智能）安全复核不代表独立真人审查，也不覆盖当前 Candidate/Finding 切片 |
| W7 Candidate/Finding 历史定向单元/契约测试 | PASS（通过） | 存储单测 83/83、候选评估单测 59/59、全量契约 129/129；证据见 [W7 元数据持久化 TDD 记录](2026-11-23_W7_CANDIDATE_FINDING_METADATA_TDD_ZH.md) |
| W7 Candidate/Finding 历史 Q15 代码/安全审查 | PASS（历史） | `codex review --uncommitted` 未发现可执行缺陷；需求与编码规范双轴复核及聚焦安全复核未发现阻断项；结果只针对 W7 变更 |
| W7 切片独立真人安全复核 | 未进行 | W7 未认证来源或审核人、未改动作授权或 Confirmed Gate；若后续工作确有独立真人审查要求，先完成 Codex 代码/安全审查，再单独列明审查对象、依据和影响，与项目所有者讨论，不将 Codex 结果等同真人签署 |
| W1-02 最新修复前全量验证 | PASS（通过，非最终） | 单元 638/638、契约 132/132、安全 1/1；`bugmaster_core` 与 `scripts` 行/分支覆盖 100%（3157/3157 条语句，1150/1150 条分支）；不含 Action.createdAt 新增回归用例 |
| W1-02 最新修复后验证 | PASS（通过） | 单元 639/639、契约 134/134、安全 1/1；行/分支覆盖 3159/3159 与 1152/1152（均 100%）；品牌、目录和 Benchmark（基准评测）结构扫描通过；Release（正式发布）门禁按预期 NO-GO，详见 [W1-02 契约绑定 TDD 记录](2026-11-25_W1_APPROVAL_EXECUTION_BINDING_TDD_ZH.md) |
| 当前 W1-02 代码/安全复核 | PASS（通过） | Codex 代码复核未发现可执行缺陷；最终安全复核未发现代码问题，文档计数歧义已修复。Approval 不绑定 surface（测试表面）的目标粒度作为未来可信网关设计事项记录。Codex 安全复核不是独立真人审查。详见 [W1-02 契约绑定 TDD 记录](2026-11-25_W1_APPROVAL_EXECUTION_BINDING_TDD_ZH.md) |
| W1-02 发布质量门禁 | NO-GO（预期） | 真实功能清单尚未冻结，功能执行证据未超过 60%，核心功能缺少实际 Happy（成功）/Negative（失败）/Edge（边界）场景；不影响本切片定向实现测试通过，产品仍不可发布 |
| W1-03 PR #21 最终 CI（持续集成）验证 | PASS（通过） | 最终 PR 头 `858d605`，GitHub Actions #145：单测 713 项（4 项按条件跳过）、契约 134/134、安全测试 1/1；行/分支覆盖 3510/3510、1286/1286，均 100%。
| W1-03 PR #22 CI（持续集成）验证 | PASS（通过） | PR #22 最终 head `10506302`，GitHub Actions #147：单测 732 项（4 项跳过）、契约 134/134、安全 1/1；行覆盖 99.83%、分支覆盖 99.70%。
| W1-03 Q15 Codex 扫描证据 | 部分核实 | PR #22 代码扫描针对 `10506302` 且无可执行发现；PR 正文声称聚焦安全扫描通过，但 GitHub 状态回执没有安全扫描 commit SHA。PR #21 最终 head 扫描回执同样未核实。 |
| W1-03 Release Gate（发布门禁） | NO-GO（预期） | 真实功能清单未冻结、功能执行覆盖未超过 60%、核心功能 Happy/Negative/Edge（成功/失败/边界）实际证据缺失；50 个 Benchmark（基准评测）场景未执行。 |
| W0-02 定向 Oracle / Session TDD | PASS（通过；另有一项 TDD 顺序偏差已记录） | Candidate Assessment 单测 71/71、Assessment Schema 契约 14/14、Candidate Schema 契约 14/14、SessionStore 134/134、MetadataStore 86/86；包含 Oracle v1、featureRef、RFC 3339 时间、JSON 整数语义和 Session 转换回归。RED/GREEN 与偏差说明见 [W0-02 跨契约审查与 TDD 记录](2026-12-02_W0_CROSS_CONTRACT_REVIEW_ZH.md)。 |
| W0-02 全量单元测试 | PASS（通过） | Python 3.12，754 项；覆盖数据 `/private/tmp/bugmaster-w0-02-final.coverage`。 |
| W0-02 行/分支覆盖 | PASS（通过，100% / 100%） | `bugmaster_core` + `scripts`：3607/3607 条语句、1346/1346 条分支。完整结果见 W0-02 TDD 记录。 |
| W0-02 100% 单元行覆盖门禁 / CI 断言 | PASS（通过） | 定向契约 6/6、单测 4/4；99/100 和 18/19 被拒绝，100/100 与 19/19 通过。本地 gate 与 GitHub `contract` workflow 一致。 |
| W0-02 全量契约/安全测试 | PASS（通过） | 契约 137/137、安全 1/1；安全测试不替代 Q15 代码/安全扫描。 |
| W0-02 品牌 / Catalog / Benchmark 结构 | PASS / PASS / PASS（结构） | `check_branding.py`、`validate_catalog.py`、`validate_benchmark.py`；Benchmark 场景本身未执行。 |
| W0-02 提交级 Q15 代码/安全扫描 | PASS（通过；精确提交） | `codex review --commit e3f86cc` 与只读聚焦安全复核均无可执行发现；两项扫描均对比提交 `e3f86cc826ce6267164e5656e6b909860ea60fd3` 与父提交 `bdfdacf9b302a146053b5f8dfc0208d01ac93ac0`。完整 PR diff 的双轴审查与安全扫描结果见 PR #23。 |
| W0-02 功能质量门禁 | NO-GO（预期） | Feature Inventory 未冻结、业务执行覆盖未超过 60%、各核心功能缺 Happy/Negative/Edge 实际执行证据；产品继续保持 Release No-Go。 |
| 历史单元测试与覆盖率 | 仅作历史参考 | 早期 PR #10 / Candidate Assessment 整合结果为 474/474、96/96 和 100% 行/分支覆盖；基线与范围均不同于当前 W7 工作树，不作为本轮门禁 |
| 业务功能覆盖率 >60% | 未达成 | 目前没有真实业务执行证据 |
| 核心 Happy（成功）/Negative（失败）/Edge（边界）场景 | 未达成 | 每个核心功能都需这三类场景的实际通过证据 |
| Release | No-Go | 全量功能、真实 Benchmark、双宿主和独立审批均未完成 |

历史发布质量门禁记录：PR #10 整合代码树 `af0e751902f230ef5e8035a51c845f5d14ab8ace` 使用覆盖 JSON `/private/tmp/bugmaster-pr10-final.json` 运行 `PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/quality_gate.py --mode release --coverage /private/tmp/bugmaster-pr10-final.json`，结果为 No-Go（不满足发布门槛）：Feature Inventory（功能清单）未冻结、真实业务覆盖未超过 60%，核心 Feature（功能）的 Happy（成功）/Negative（失败）/Edge（边界）场景执行证据缺失。该历史 Benchmark（基准评测）仅检查清单结构，50 个场景未执行。

初始验证的命令与实际输出记录在 [基线验证记录](2026-11-18_INITIAL_BASELINE_VERIFICATION_ZH.md)。Scope 风险辅助函数、本地 OpenAPI 静态发现 CLI（命令行工具）、Scope/Approval/Action Schema、Session Schema、R2 缺少可信审批网关时拒绝派发和 W6-04 重放门禁的 RED/GREEN/REFACTOR/VERIFY 证据分别见 [范围与风险门禁 TDD 记录](2026-11-18_SCOPE_GATE_TDD_ZH.md)、[OpenAPI 发现 TDD 记录](2026-11-18_OPENAPI_DISCOVERY_TDD_ZH.md)、[Scope Schema TDD 记录](2026-11-18_SCOPE_SCHEMA_TDD_ZH.md)、[Approval 与 Action Schema TDD 记录](2026-11-18_APPROVAL_ACTION_SCHEMA_TDD_ZH.md)、[Session Schema TDD 记录](2026-11-19_SESSION_SCHEMA_TDD_ZH.md)、[R2 门禁 TDD 记录](2026-11-18_R2_GATE_TDD_ZH.md)、[Session Revision 持久化 TDD 记录](2026-11-19_SESSION_REVISION_STORE_TDD_ZH.md)、[Checkpoint 跨存储引用 TDD 记录](2026-11-19_CHECKPOINT_REFERENCE_VALIDATION_TDD_ZH.md)、[回放门禁 fail-closed TDD 记录](2026-11-19_REPLAY_GATE_FAIL_CLOSED_TDD_ZH.md)、[Candidate Assessment（候选评估）](2026-11-22_CANDIDATE_ASSESSMENT_TDD_ZH.md) 和 [Oracle/Evidence 本地绑定切片](2026-11-23_W7_ORACLE_EVIDENCE_PROVENANCE_TDD_ZH.md)。人工审核与浏览器工具调研见 [审核边界与浏览器工具调研](2026-11-22_BROWSER_TOOLING_AND_HUMAN_REVIEW_ASSESSMENT_ZH.md)。

11 个独立包的离线构建/闭包/摘要核验见 [Standalone 打包验证记录](2026-11-18_STANDALONE_PACKAGING_VERIFY_ZH.md)。

## 计划对齐与执行顺序

1. PR #22 已合并到 main，远端 main 为 `bdfdacf9`；W0-02 运行时代码提交 `e3f86cc` 与验证记录已推送到 develop。PR #23 从 develop 指向 main。PR #22 CI 对应 732/4 跳过、134、1 项结果。
2. W0-01 的既定验收证据已在仓库。W0-02 已定义并实现 Session 状态转换表，修复 CandidateAssessment 的 Oracle v1、完整身份/目标绑定和重复快捷路径；全量验证及绑定 `e3f86cc` 的 Q15 代码/安全扫描均通过，完整 PR diff 的双轴审查也已通过。TDD 顺序偏差见审查记录；PR #23 等待 CI 和项目所有者手动审阅/合并。
3. 计划顺序存在一处需显式处理的历史差异：W1-02、W1-03 已合并，而任务清单仍将 W1-01 列为二者的依赖且 W1-01 尚未整体验收。不得把 W1-02/03 的完成误记为 W1-01 完成；在 W1-01 关闭前，要核对其剩余范围和依赖边，不扩展 Q1–Q17 范围。
4. W5-01 的可信审批来源尚未解决，can_dispatch() 继续对所有风险等级拒绝；依赖该来源的 W5-02/W6-01 暂停。W10-02 本轮仅补充调研映射，工具未安装、Browser Case（浏览器用例）未运行；双宿主实测仍等 W5-02、W7-02、W9-02。
5. 后续每个 PR（拉取请求）先由 Codex 按 Q15 完成代码扫描；R2/R3 改动对同一提交另做 Codex 安全扫描，再由项目所有者确认并手动合并。若具体工作有独立真人审查要求，先列出对象、依据和影响单独讨论；Q16（公开发行双人授权）仍由两名不同真人执行。
6. 每次只推进一个工作切片。W0-02 的实现、定向与全量验证、独立复审、Q15 扫描已完成，PR #23 等待项目所有者手动审阅/合并。PR 合并并将 develop 快进到最新 main 后，再开始 W1-01。所有已验证、待执行和历史证据分开记录。

