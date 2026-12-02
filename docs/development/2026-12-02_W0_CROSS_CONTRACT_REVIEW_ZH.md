# W0-02 跨契约审查与 TDD 记录

**日期：** 2026-12-02
**分支：** `develop`
**代码基线：** `bdfdacf9b302a146053b5f8dfc0208d01ac93ac0`（PR #22 合并后的本地基线）
**状态：** W0-02 初始实现提交为 `e3f86cc826ce6267164e5656e6b909860ea60fd3`；最终 PR diff 复核发现的 `featureRef` 校验缺口已由 `7aa92b19944244900ad2dec67862eebd66bae7ff` 修复，并补充 RED/GREEN 证据。个人仓库 PR [#23](https://github.com/naodeng/bugmaster/pull/23) 保持开放并等待 CI 与项目所有者手动审阅/合并；新修复提交和本记录会随 `develop` 更新。自动合并未启用。记录也保留一项 CandidateStore 绑定 RED 顺序偏差。
**运行环境：** Python 3.12；测试依赖位于 `/private/tmp/bugmaster-final-verification-deps`。

## 方向审查结论

本轮没有发现 Q1–Q17 冻结范围或 v0.1 完整 MVP 方向发生偏移。发现的是现有实现、Schema 和文档之间的可执行契约缺口。修复只使既有 Oracle 评估和 Session 生命周期约束与契约一致，没有增加新的产品能力或缩小发布范围。

BugMaster 仍为 Release No-Go：功能清单尚未冻结，业务执行覆盖没有超过 60%，核心功能缺少 Happy/Negative/Edge 实际执行证据，50 个 Benchmark 场景未执行，授权网关、浏览器运行时和双宿主也未完成。

## 审查发现与处理

1. **Oracle v1 字段不兼容。** Candidate Assessment 原先要求 Oracle 提供 Schema 未定义的 `status="validated"` 和 `sourceRef`，导致 Schema 合法的 Oracle 被当作未确认。现在评估器接受封闭的 Oracle v1 结构，使用 `source.reference` 和来源指纹；Schema 禁止的额外字段（包括 `status`、`sourceRef`）会使 Oracle 不适用。Schema 不定义 Oracle 验证状态，因此缺少可信来源适配时仍不能据此确认 Finding。
2. **Oracle 目标和引用绑定不完整。** Candidate 评估现在要求完整 identity，且 `identity.oracleRef` 必须等于 Candidate 顶层 `oracleRef`，`identity.targetRef` 必须等于 Oracle `appliesTo.targetRef`。缺少、不完整或不匹配的绑定将得到 `needs_review` 和 `ORACLE_UNCONFIRMED`。Candidate Schema 的 identity 字段仍可选；该约束只控制当前 helper 能否把 Oracle 判定为适用，不改变 Schema 接受范围。
3. **重复快捷路径绕过 Oracle 校验。** 独立复审发现传入 `duplicate_of` 时，helper 会先返回 `duplicate`，未验证 Oracle。现在只有 Oracle v1 结构和 Candidate 目标/Oracle 引用绑定有效时，才会返回 `duplicate`；否则转入普通评估并保持 `needs_review`。
4. **Session 生命周期缺少转换校验。** 新 Session 现在必须以 revision 1 / `created` 开始；追加 revision 与读取既有历史都检查同一转换表。转换表及其状态语义见双语 `03-contracts.md` 和 Schema README。相同状态允许元数据 revision；`completed`、`failed`、`cancelled` 为终态。按早期 v1.0 行为写入、但不符合新表的历史会 fail-closed，不自动迁移或改写。用户明确选择严格兼容策略；检查的两个本地工作树均没有 `.bugmaster` Session 数据。生命周期状态不等于执行授权或安全恢复许可。
5. **Candidate Oracle 功能绑定缺口。** Candidate Schema 没有 `featureRef`，评估器只要求 Oracle 的 feature 引用非空，未确认它与候选所针对的功能一致。现在 Candidate 和 Assessment Schema 各增加可选 `featureRef`，评估要求其与 Oracle `appliesTo.featureRef` 一致；缺失或不匹配时返回 `needs_review`，Assessment 输出携带该字段，CandidateStore 校验嵌入字段一致并禁止它跨 revision 改变。可选字段维持旧记录的结构兼容，但旧记录缺少功能绑定时不能获得 `candidate` / `duplicate` 暂定结论。
6. **权威路径/字段说明与实现不一致。** 双语架构、契约及 Schema README 已区分目标路径与实际持久化；Candidate 和 Finding 的 revision 目录及 `metadata.head` 均已列出；Action Journal 仅保存意图摘要及部分绑定字段，不能还原完整规范化 Action；`terminal` 是本地恢复诊断值，不是规范 Recovery 状态；`testSurface` 与 Candidate/Finding 的观测表面字段映射已说明。相关存储和管线仍未实现的部分继续明确标注。
7. **Oracle 时间格式与 Schema 不一致。** Oracle Schema 的 `date-time` 格式检查接受 RFC 3339 小写 `t` / `z`，但运行时正则及解析器只接受大写。现在运行时规范化分隔符大小写后使用 `datetime.fromisoformat()`，保留时区和日期有效性检查，使 helper 与 Schema 对同一 Oracle 时间值的判断一致。
8. **Oracle 整数字段与 JSON Schema 数值语义不一致。** Draft 2020-12 将 `1.0` 等无小数部分的 JSON 数值视作 `integer`，但运行时要求 Python `int`。现在 `_is_json_integer()` 接受原生整数和无小数部分的有限 Python 浮点值，同时排除布尔值；Oracle `revision` 和 `source.byteLength` 的运行时校验与 Schema 一致。
9. **Candidate featureRef Schema 接受空白字符串。** `minLength: 1` 会接纳仅含空格的值，但运行时 `_nonempty()` 会拒绝，CandidateStore 因而可存入无法评估的候选。Candidate 与 Assessment Schema 现使用和 Oracle 相同的非空白字符约束，阻止此类记录进入存储。
10. **单元覆盖率规范与实际门禁冲突。** 会话提供的当前工程规范要求维护范围内生产单元代码行覆盖 100%，仓库文件和 `quality_gate.py` / CI 却采用 85%。现将脚本、CI 断言、PR 模板及当前规范说明统一到 100%，分支覆盖单独测量和报告；2026-12-01 的 85% 决策作为历史保留，并由本轮明确指示取代。
11. **Review event 接受 Schema 无效的 `featureRef`。** 最终 PR diff 复核发现 `_append_review_event()` 校验 Assessment 字段时遗漏新增的可选 `featureRef`。当调用方传入 `null` 或纯空白值，`append_review_event()` 会返回违反 Candidate Assessment Schema 的结果，之后 CandidateStore 才会拒绝。现要求该字段若存在必须为非空白字符串；字段缺省仍兼容。

## TDD 证据

### RED

- 首轮 Oracle 回归测试先以 Schema 合法的 Oracle 输入运行，运行时错误返回 `needs_review` 而非预期的 `candidate`；Session 新建非 `created` 状态、`completed → running` 及非法转换表测试先因没有触发拒绝而失败。
- 独立安全复审指出额外字段和身份缺失可能绕过 Oracle 目标绑定。加入回归断言后，以下命令按预期失败：
  - `PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_candidate_assessment.py -q`：64 项中 4 项失败，分别为缺少/不完整 identity、identity 与顶层 Oracle 引用不一致、Oracle 附加 `status="draft"` 未被拒绝。
  - `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m unittest discover -s tests/contracts -p test_candidate_assessment_schema.py -q`：14 项中 1 项失败；Oracle Schema 拒绝额外 `status` 字段，但运行时评估仍输出 `candidate`。
- 第二轮复审发现 `duplicate_of` 快捷路径没有验证 Oracle。新增 `test_duplicate_requires_a_valid_applicable_oracle` 后，Candidate Assessment 单测 65 项中 1 项失败：无效 Oracle 时实际返回 `duplicate`，预期 `needs_review`。
- featureRef 复审新增跨功能 Oracle、缺少 Candidate featureRef、Assessment 输出复制字段、Candidate/Assessment Schema 可选字段和 CandidateStore 嵌入字段绑定测试。实现前 RED：Candidate Assessment 单测 67 项中 2 项失败、1 项错误；Candidate Assessment Schema 契约 14 项中 1 项错误；Candidate Schema 契约 12 项中 1 项失败。失败表现分别是跨功能/无功能绑定仍返回 `candidate`、Assessment 缺少 `featureRef`、Schema 拒绝该字段。
- CandidateStore 字段绑定的 RED 曾因实现提前恢复而未被观察到；随后临时移除 `linked_fields` 中的 `featureRef` 并单独运行 `test_candidate_assessment_feature_ref_must_match_candidate`，观察到预期失败（不抛 `MetadataStoreError`）；恢复绑定后定向测试通过。
- 首轮 Q15 代码扫描指出 Candidate `featureRef` 可在 revision 中改变，并保留旧 decision/evidence。核对 `CandidateStore._validate_transition()` 后确认字段不在身份不可变列表。新增 `test_candidate_feature_ref_cannot_change_across_revisions`，修复前单测 `1/1 FAIL`，因预期 `MetadataStoreError` 未抛出；将 `featureRef` 纳入不可变字段后，同一命令 `1/1 PASS`。
- 复核记录：CandidateStore 的 Assessment 字段绑定测试是在生产实现改动前写入，但当时没有先运行该专用测试并记录 RED。首轮修复后经代码评审指出；为复验，临时回到无 `featureRef` 比较/不可变约束的基线状态，两个相关测试 `2/2 FAIL`，再应用约束后 `2/2 PASS`。这补充了当前行为的 RED/GREEN 证据，但不掩盖首次实现遗漏的 RED 执行顺序，作为本轮 TDD 流程偏差记录。
- 第二轮 Q15 代码扫描指出 Schema 合法的 RFC 3339 小写分隔符会被运行时拒绝。新增单测 `test_oracle_accepts_schema_valid_lowercase_rfc3339_separators`，以及 Schema/runtime 联测；修复前单测 1 项含 3 个子用例全部失败，契约测试 1 项含 3 个子用例全部失败，实际决策为 `needs_review`。运行时规范化后，两条定向测试均通过。
- 第三轮代码扫描指出 Oracle Schema 接受 `revision: 1.0` / `source.byteLength: 6.0`，但运行时精确 `int` 检查将其拒绝。新增 integral JSON 数字与布尔值拒绝单测，以及 Schema/runtime 联测；修复前单测 2 个 integral 子用例失败，契约测试 2 个子用例失败；添加 `_is_json_integer()` 后定向单测 `2/2 PASS`、契约用例 `1/1 PASS`，其中布尔值仍为 `needs_review`。
- Spec 复核指出 Candidate 和 Candidate Assessment Schema 接纳纯空白 `featureRef`。新增 `test_candidate_feature_refs_must_not_be_blank` 与 `test_candidate_store_rejects_blank_feature_ref`；修复前分别 `1/1 FAIL`（Schema 未报错）和 `1/1 FAIL`（存储未拒绝）。给两份 Schema 增加与 Oracle 相同的非空白模式后，两条定向测试均通过；同时把 Candidate `metadata.head` 补入双语持久化路径表。
- 覆盖门禁审查发现仓库仍以 85% 放行，与当前用户提供的 100% 单元行覆盖规范冲突。先更新 `test_quality_gate.py` 和 `test_script_tools.py` 的门槛行为，再运行 RED：契约测试 `6` 项中 `2` 项失败（本地和 CI 对 `99/100` 放行）；单元定向测试 `4` 项中 `1` 项失败（本地门禁对 `99/100` 放行）。
- PR #23 最终范围复核新增 `test_review_event_rejects_invalid_assessment_feature_ref` 后先运行 RED：定向命令 `PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p 'test_candidate_assessment.py' -k test_review_event_rejects_invalid_assessment_feature_ref -v` 的 1 项测试、2 个子用例均失败，`None` 与纯空白 `featureRef` 都未抛出预期 `review-assessment-invalid`。随后才添加生产校验。

### GREEN

- Candidate Assessment 使用 Oracle v1 的规范字段，并在身份、目标、功能绑定不完整或不一致时保持 `needs_review`；Assessment 输出复制可选 `featureRef`，CandidateStore 校验它与 Candidate 一致且不可跨 revision 改变。SessionStore 强制初始状态和 revision 状态迁移，并在读取历史时 fail-closed。新增/调整的转换表单测、Oracle 单测和 Schema 契约测试通过。
- featureRef、时间及 JSON 整数语义修复后的定向结果：Candidate Assessment 单测 `71/71 PASS`；Candidate Assessment Schema 契约 `14/14 PASS`；Candidate Schema 契约 `14/14 PASS`；SessionStore `134/134 PASS`；MetadataStore `86/86 PASS`。完整测试结果见 VERIFY 表。
- 覆盖门禁改为拒绝一条及以上未覆盖生产语句后，本地质量门禁与 GitHub `contract` workflow 的定向测试通过：契约 `6/6 PASS`、单元定向 `4/4 PASS`；`99/100` 和 `18/19` 被拒绝，`100/100`、`19/19` 通过。中英文贡献指南、产品说明、测试说明、工程手册、门禁策略和 PR 模板已同步为 100%。
- `append_review_event()` 现在与 Candidate Assessment Schema 一致：若 `featureRef` 存在，则需通过 `_nonempty()`；缺省保持可选。新增回归测试的两个非法子用例通过，Candidate Assessment 单测 `72/72 PASS`。
- 增补修复后的全量结果：单测 `755/755 PASS`、契约 `137/137 PASS`、安全 `1/1 PASS`；行覆盖 `3608/3608`、分支覆盖 `1346/1346`，均为 100%。

### REFACTOR

- 审阅最终实现后，把状态语义、Oracle 封闭字段和身份绑定同步到英文/中文契约与 Schema README。没有增加独立层或改变对外 Schema 的可选字段。

### VERIFY

全量测试、覆盖率与静态门禁针对基线 `bdfdacf9b302a146053b5f8dfc0208d01ac93ac0` 上的 W0-02 工作树；运行时代码提交为 `e3f86cc826ce6267164e5656e6b909860ea60fd3` 和 `7aa92b19944244900ad2dec67862eebd66bae7ff`。完整 PR diff 的最终 Q15 复核以 PR #23 当前 head 为准。

| 检查 | 结果 | 证据 |
|---|---|---|
| 全量单元测试 | PASS | `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m coverage run --branch --source=bugmaster_core,scripts --data-file=/private/tmp/bugmaster-w0-02-pr23-final.coverage -m unittest discover -s tests/unit -q`；755/755。 |
| 行覆盖 | PASS | `bugmaster_core` + `scripts`：3608/3608（100%）。 |
| 分支覆盖 | PASS | 同一覆盖数据：1346/1346（100%），单独报告，不与行覆盖混算。JSON：`/private/tmp/bugmaster-w0-02-pr23-final.json`。 |
| 全量契约测试 | PASS | `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m unittest discover -s tests/contracts -q`；137/137。 |
| 100% 单元行覆盖门禁与 CI 检查 | PASS | `tests/contracts/test_quality_gate.py` 6/6、`tests/unit/test_script_tools.py -k quality_gate` 4/4；99/100 与 18/19 被拒绝，100/100 与 19/19 通过。 |
| 安全测试 | PASS | `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m unittest discover -s tests/security -q`；1/1。此结果不替代 Q15 安全扫描。 |
| Q15 代码扫描 | PASS | 对 PR #23 的首次最终范围复核在 head `05a532673dd0aed1afc07f80f6c00c334ac4026a` 发现一项 P2（`append_review_event()` 未校验可选 `featureRef`）；已在 `7aa92b19944244900ad2dec67862eebd66bae7ff` 修复。修复后的完整 PR diff 复扫结果记录在 PR #23。 |
| Q15 聚焦安全扫描 | PASS | 初始提交 `e3f86cc826ce6267164e5656e6b909860ea60fd3` 相对父提交的扫描无可执行发现；修复后的完整 PR diff 安全复扫结果记录在 PR #23。 |
| 品牌 / Catalog / Benchmark 结构 | PASS / PASS / PASS（结构） | `python3.12 scripts/check_branding.py`；`python3.12 scripts/validate_catalog.py`；`python3.12 scripts/validate_benchmark.py`。Benchmark 场景未执行。 |
| Diff 空白检查 | PASS | `git diff --check`。 |
| 功能质量门禁 | NO-GO（预期） | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-w0-02-pr23-final.json`；原因是功能清单未冻结、业务覆盖未超过 60%、各核心功能缺少 Happy/Negative/Edge 执行证据，不是本切片单测失败。 |

## 剩余限制与状态

- 用户确认 Session 采用严格 fail-closed：早期 v1.0 历史若不符合生命周期转换表，读取会被拒绝；不自动迁移、不原地改写。两处本地工作树均无 `.bugmaster` Session 数据，因此当前没有需处理的历史记录；未来若需兼容，必须先制定显式迁移方案。
- Candidate/Oracle 来源、证据来源和审核人身份仍未经认证；`candidate` 仍是本地暂定筛选结果，不能通过 Confirmed Gate。
- Scope/Oracle 持久化、完整 Action 意图持久化、可信恢复/授权、证据原件存储、Finding 报告与跨记录流水线仍未实现。
- 初始代码提交 `e3f86cc826ce6267164e5656e6b909860ea60fd3` 的 Q15 代码/安全扫描无可执行发现；完整 PR 复核在 `05a5326` 找到并驱动修复一项 P2。修复 commit 为 `7aa92b19944244900ad2dec67862eebd66bae7ff`，完整 PR diff 的修复后代码/安全复扫结果记录在 PR #23。
- PR #23 保持开放；上述修复和 TDD 记录完成后会推送到 `develop`，等待新的 CI 与项目所有者手动审阅/合并。
