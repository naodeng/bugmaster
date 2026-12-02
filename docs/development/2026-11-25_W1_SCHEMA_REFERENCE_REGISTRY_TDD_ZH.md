# W1-03 Schema 引用完整性与版本兼容 TDD 记录

- **日期：** 2026-11-25
- **工作流 / 功能义务：** W1-03 / `TDD-CON-012..020`
- **风险级别：** R2
- **开发分支：** `develop`
- **基线：** PR #20 合并提交 `42f9b5db5a2085fb6ce4e8c1f2db4582389179ef`
- **实现提交：** `f2a3d3a333b6b88e01c564a10cb42954ef845fc1`
- **PR #21 首轮复核修复提交：** `a80e57b29d32e17c3a24764faac7ef7c91773c6b`
- **PR #21 第二轮复核修复提交：** `2c44652738b74b11ec7962abd5e977b9bb98bdd6`
- **PR #21 第三轮复核修复提交：** `82d3847f6edbeb7aead99f75d061e74d52762433`
- **状态（2026-11-26 快照）：** PR #21 三轮 Codex Review（代码审查）的五条 P2 意见和一项 Spec（方案）复核缺口已修复；后续完整分支复核又发现一项 URI（统一资源标识符）解析错误类型边界问题，已由提交 `8ad7683` 修复。该快照时全量单测 681/681、契约测试 134/134、安全测试 1/1，语句与分支覆盖率均为 100%；当时最终 Q15 安全扫描仍待完成。PR #21 后续通过 CI 并已合并；PR 正文记载 Q15 扫描无可执行发现，但最终 head 的扫描回执未能从可见记录中核实，详见文末“合并后状态”及“合并后代码审计复核”。

## 范围

为仓库内 `schemas/*.schema.json` 增加封闭的本地 Schema（数据结构规则）注册表，并让契约绑定和 Candidate/Finding（候选记录/缺陷记录）元数据存储复用同一加载器。只校验 Schema 定义、版本、ID（规则标识）和 `$ref` / `$dynamicRef`（规则引用）闭包。

不验证业务记录引用是否存在或可信，不认证来源或审核人，不改变动作授权与派发，不保存证据原件，不接入浏览器运行时。当前改动不要求独立真人安全审查；Codex 代码/安全复核不等同于真人签署。

## RED：失败用例先行

- 将新增注册表用例放入 PR #20 基线工作树运行，得到 `ModuleNotFoundError: No module named 'bugmaster_core.schema_registry'`，确认基线尚无该能力。
- 针对复核发现的边界先加回归用例：根 `$id` 的空片段、引用到字符串或非法 Schema 对象。运行时 23 项用例中这 3 项失败；分别复现空片段被接受、无效目标被延迟到实例校验时才崩溃。
- 针对 URI（统一资源标识符）等价但大小写/默认端口不同的重复 ID，加根级与嵌套级用例。运行时 26 项用例中这 2 项失败。
- 针对 URI 等价写法的跨文件引用，加本地解析正例。运行时 30 项用例中该例以 `schema-reference-unresolved` 失败。

## GREEN：实现及重构

- 新增 `bugmaster_core.schema_registry`：检查 Draft 2020-12、绝对且无片段的根/嵌套 `$id`、规范化后的 ID 唯一性和固定的 `主版本号.次版本号` `schemaVersion`。
- 使用 `referencing.Registry` 注册根与嵌套资源；只映射已加载本地资源的 URI 等价引用，不添加网络检索器。未知资源仍失败关闭。
- 对 `$ref` 和 `$dynamicRef` 的解析结果再次校验 Draft 2020-12 Schema；对象 Schema 与布尔 Schema 均合法，标量或非法结构在加载时拒绝。
- 依赖 `Resource.subresources()` 识别 Schema 子规则，避免扫描 `default`（默认值）中的普通数据对象；嵌套 `$id` 采用有效基准 URI 解析相对引用。
- `contract_binding` 与 `metadata_store` 改用共享加载器；既有元数据读取错误仍包装为 `MetadataStoreError` 并失败关闭。

## VERIFY：验证证据

环境：macOS；Python 3.12.16；`jsonschema[format-nongpl]==4.26.0`、`coverage.py` 来自 `/private/tmp/bugmaster-provenance-test-deps`。

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，30/30 |
| 全量单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -q` | PASS，669/669 |
| 契约测试 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/contracts -q` | PASS，134/134 |
| 安全测试集 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/security -q` | PASS，1/1；不替代 Q15 源码安全扫描 |
| 全量行/分支覆盖率 | `COVERAGE_FILE=/private/tmp/bugmaster-w1-03.final.coverage PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q`，随后 `coverage report -m --fail-under=100` | PASS，3294/3294 行、1200/1200 分支，均为 100%；JSON：`/private/tmp/bugmaster-w1-03-final-coverage.json` |
| 品牌、目录、基准清单 | `python3.12 scripts/check_branding.py`；`python3.12 scripts/validate_catalog.py`；`python3.12 scripts/validate_benchmark.py` | PASS；基准清单仅通过结构校验，场景未执行 |
| Diff 空白检查 | `git diff --check` | PASS |
| Release Gate（发布门禁） | `python3.12 scripts/quality_gate.py --mode release --coverage /private/tmp/bugmaster-w1-03-final-coverage.json` | 按预期 NO-GO：功能清单未冻结、真实功能覆盖未超过 60%、核心功能缺少 Happy/Negative/Edge 实际执行证据；不是本切片测试失败 |
| Q15 Codex 代码扫描 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps codex review --uncommitted` | PASS；最终扫描未发现可执行缺陷；扫描输出 `/private/tmp/bugmaster-w1-03-code-review-final3.txt`，扫描包含 669 个单测通过证据 |
| Q15 Codex 聚焦安全扫描 | 完整命令见下方 | PASS；针对提交 `f2a3d3a333b6b88e01c564a10cb42954ef845fc1` 未发现可执行安全问题；输出 `/private/tmp/bugmaster-w1-03-security-review-final.txt`。只读源码审查；未检查部署/打包，也未执行完整渗透测试，不代表独立真人审查 |

安全扫描命令：

```bash
PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps codex exec --sandbox read-only -C /Users/inaodeng/.codex/worktrees/w5-scope-action-gateway/bugmaster "Perform a focused security review of committed W1-03 changes from base 42f9b5d to commit f2a3d3a. Read the diff and source only; do not modify files or execute code. Inspect schema file/path handling, URI ID normalization, local alias registration, reference resolution and target validation, error/fail-closed behavior, and confirm whether any network retrieval or authorization/dispatch/provenance boundary changed. Report actionable findings with severity and file/line, or explicitly report no actionable security defects. State scope limits; do not claim an independent human review or full penetration test." > /private/tmp/bugmaster-w1-03-security-review-final.txt 2>&1
```

完整产品仍为 Release No-Go（暂不发布）。本切片未改变 W5 的 fail-closed（失败时保持阻断）授权边界，也未解除 Q16 公开发布的双人授权要求。

## PR #21：Codex 代码审查意见修复

PR #21 的 Codex Review（代码审查）在提交 `7176b34` 上指出两处 P2 问题：

1. URI（统一资源标识符）等价别名解析到本地资源后，目标资源内的相对 `$ref`（Schema 规则引用）仍沿用别名基准 URI，导致本地注册的子资源无法解析。
2. `$ref` 指向 `default`（默认值）等普通数据对象时，目标对象会作为 Schema（数据结构规则）执行；旧逻辑校验其结构后没有继续检查其中的传递引用，未注册的外部引用会延迟到实例验证时才失败。

### RED：复现审查发现

- 新增三份本地 Schema（数据结构规则）的回归用例：A 通过大写主机名与默认端口别名引用 B，B 再以 `c.json` 相对引用 C；旧实现加载成功，但验证合法嵌套记录时抛出 `Unresolvable: c.json`。
- 新增目标指向 `properties.payload.default` 的用例，其中目标对象含未注册外部 `$ref`；旧实现未在加载期抛出 `SchemaRegistryError`。
- 增加递归 `$ref`（规则引用）场景，要求引用闭包遍历在环路中终止。

### GREEN：修复

- 改用待处理资源队列递归检查每个已解析目标及其 Schema 子规则；仍通过 `Resource.subresources()` 区分 Schema 与普通数据，只有被实际引用的 `default` 对象才作为 Schema 检查。
- 解析到 URI 等价的已注册别名后，保留运行时有效基准 URI，并沿相对引用补齐本地别名解析。候选目标仍必须命中已加载本地资源，不增加网络取回。
- 使用 `(contents 对象身份, 有效基准 URI)` 作为访问键，终止递归闭包遍历，同时保留同一资源在不同别名基准下的解析。
- 对片段引用保留当前基准 URI，支持不透明 `urn:` 根 URI 下的本地引用。

### VERIFY：复核修复验证

环境：macOS；Python 3.12.16；依赖位于 `/private/tmp/bugmaster-provenance-test-deps`。验证对应修复提交 `a80e57b29d32e17c3a24764faac7ef7c91773c6b`。

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | 35/35 通过 |
| 全量单测 | `COVERAGE_FILE=/private/tmp/bugmaster-pr21-review-fix.coverage PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | 674/674 通过 |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q` | 134/134、1/1 通过 |
| 行 / 分支覆盖率 | `python3.12 -m coverage report -m --fail-under=100` | 3311/3311 语句、1204/1204 分支，均 100%；JSON：`/private/tmp/bugmaster-pr21-review-fix-coverage.json` |
| 品牌、目录、基准清单及 Diff | `check_branding.py`、`validate_catalog.py`、`validate_benchmark.py`、`git diff --check` | 通过；基准场景未执行 |
| Release Gate（发布门禁） | `python3.12 scripts/quality_gate.py --mode release --coverage /private/tmp/bugmaster-pr21-review-fix-coverage.json` | 按预期 NO-GO：功能清单未冻结、业务执行覆盖未超过 60%、核心 Happy/Negative/Edge 场景缺少实际证据 |
| 代码方案审查 | Standards（规范）与 Spec（方案） | 均无发现；聚焦安全复核也未发现可确认问题。安全复核为只读代码审查，不等于独立真人审查或渗透测试 |
| Q15 Codex 代码/安全扫描 | 待完成 | 修复提交尚未推送到 PR #21；推送后触发针对最新 PR 头的代码与安全扫描，收到结果前不标记通过 |

## PR #21：第二轮复核意见与引用资源边界修复

提交 `bbb82c5` 的复扫又发现两条 P2：嵌套相对 `$id` 以有效 URI 注册后可能在 `Registry.crawl()`（注册表遍历）中被再次拼接；JSON Pointer（JSON 指针）穿过带 `$id` 的子 Schema 后，闭包检查需要沿用该路径实际更新的 URI 基准。Spec（方案）复核还发现：被实际引用的 `default`（默认值）对象如果含有自己的 `$id` 子资源，这些子资源必须先进入本地注册表，才能检查其相对引用。

### RED：复现第二轮发现

- 资源 ID 重复拼接：以嵌套 `$id: "a/n.json"` 构造冲突；复核复现中，缺少 `mustHave` 的实例曾被错误接受。最终回归用例固定验证重复拼接产生的 URI 不会被注册，避免依赖 `Registry.crawl()` 内部集合顺序。
- JSON Pointer 基准丢失：根 Schema 的指针穿过 `$id: "sub/n.json"` 后指向含 `$ref: "allowed.json"` 的普通数据对象。旧代码按根 URI 加载成功，未按子资源 URI 拒绝缺失的 `sub/allowed.json`。
- 被引用默认值的子资源：目标对象声明绝对 `$id`，内部子 Schema 用相对 `$id` 和相对 `$ref`；旧代码以 `schema-reference-unresolved:sub/nested.json` 失败。

### GREEN：第二轮修复

- 在注册表专用深拷贝中把相对嵌套 `$id` 固定为有效绝对 URI，再注册资源；当时校验器仍读取原始 Schema。该实现于 2026-12-01 经复核后修正，见文末“动态锚点运行时基址一致性修复”。
- 用 `Resource.pointer()`（资源指针解析）和 `_BaseUriTracker`（基准 URI 跟踪器）跟踪 JSON Pointer 穿过的子资源基址，不再读取 `Resolver` 的私有属性。解析结果按该基址继续检查和解析传递引用。
- 将注册逻辑汇总到 `register_resources()`：只有目标对象实际被 `$ref` 或 `$dynamicRef` 引用后，才注册该 Schema 及其嵌套资源；校验重复 ID 后，再检查其引用闭包。未被引用的 `default` 仍作为普通数据跳过。

### VERIFY：第二轮复核修复

环境：macOS；Python 3.12.16；固定依赖位于 `/private/tmp/bugmaster-provenance-test-deps`。当前本地修复尚未推送，Q15 最终 PR 头代码/安全扫描待完成。

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，38/38 |
| 全量单测 | `COVERAGE_FILE=/private/tmp/bugmaster-pr21-finalfix.coverage PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，677/677 |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q` | PASS，134/134、1/1 |
| 行 / 分支覆盖率 | `python3.12 -m coverage report -m --fail-under=100` | PASS，3343/3343 语句、1212/1212 分支，均 100%；JSON：`/private/tmp/bugmaster-pr21-finalfix-coverage.json` |
| 品牌、目录、基准清单及 Diff | `check_branding.py`、`validate_catalog.py`、`validate_benchmark.py`、`git diff --check` | PASS；基准场景未执行 |
| Release Gate（发布门禁） | `python3.12 scripts/quality_gate.py --mode release --coverage /private/tmp/bugmaster-pr21-finalfix-coverage.json` | 按预期 NO-GO：功能清单未冻结、业务执行覆盖未超过 60%、核心 Happy/Negative/Edge 场景缺少实际证据 |
| Standards（规范）/ Spec（方案）/ 安全代码复核 | 当前修复差异 | 均无可执行问题；不等同独立真人审查或完整渗透测试 |
| Q15 Codex 代码/安全扫描 | 最新本地修复待扫描 | 第二轮发现的两条 P2 已修复；推送后重新触发 PR 头代码与安全扫描 |

## PR #21：第三轮复核意见与 Pointer 基准一致性修复

日期：2026-11-26。PR 最新复扫发现第五条 P2：当 JSON Pointer（JSON 指针）指向普通 `default`（默认值）对象，且对象内 `$id` 改变目录时，加载期曾按新 `$id` 检查嵌套引用，而运行时沿用 Pointer 实际解析基准；因此闭包检查可能检查错误目标或遗漏运行时缺失引用。

### RED：复现

- 新增根 `$id` 为 `https://example.test/root.json` 的正向夹具，`default` 声明 `$id: "sub/target.json"` 并引用 `allowed.json`，但本地只注册 `/sub/allowed.json`。旧实现没有在加载期拒绝，失败输出为 `SchemaRegistryError not raised`。
- 再新增只注册根目录 `/allowed.json` 的正向实例校验，要求加载期闭包与运行时均使用同一目标，并实际执行目标 Schema 约束。

### GREEN：修复

- 对 JSON Pointer 目标使用 `Resource.pointer()`（资源指针解析）得到的有效 URI（统一资源标识符）作为运行时与闭包检查基准。
- 若指针命中尚未注册为 Schema 子资源的普通数据对象，跳过其根对象资源注册，不把对象自身 `$id` 再作为 URI 边界；仍遍历并注册其下由 JSON Schema 规则识别的嵌套子资源。
- 即使目标对象自身 `$id` 不作为运行时边界，仍校验其格式和在当前基址下是否可解析，保留不透明 `urn:` 根 URI 下拒绝无效相对 ID 的既有约束。

### VERIFY：第三轮复核修复

环境：macOS；Python 3.12.16；测试依赖来自 `/private/tmp/bugmaster-provenance-test-deps`。覆盖数据来自包含当前工作区源码快照的临时副本。

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 新增回归 RED | `PYTHONPATH=/private/tmp/bugmaster-jsonschema python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k referenced_default_id_does_not_change_pointer_runtime_base -v` | 修复前 FAIL：`SchemaRegistryError not raised` |
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，41/41 |
| 全量单测与覆盖采集 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，680/680；覆盖 JSON：`/private/tmp/bugmaster-pr21-fifth-review-coverage.json` |
| 行/分支覆盖率 | 读取以上 JSON 的 `totals` | PASS，3355/3355 语句、1218/1218 分支，均 100% |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q` | PASS，134/134、1/1 |
| 品牌、目录、基准清单结构 | `check_branding.py`、`validate_catalog.py`、`validate_benchmark.py` | PASS；基准场景未执行 |
| 发布门禁 | `python3.12 scripts/quality_gate.py --mode release --coverage /private/tmp/bugmaster-pr21-fifth-review-coverage.json` | 按预期 NO-GO：功能清单未冻结、业务执行覆盖未超过 60%、核心 Happy/Negative/Edge 场景缺少实际证据 |
| Standards / Spec / 聚焦安全复核 | 当前代码与测试差异 | 无可执行发现；安全复核为只读代码检查，不代表独立真人审查或完整渗透测试 |
| Q15 Codex 代码扫描 | PASS（通过） | PR 头 `4a4c46d` 扫描完成，无新发现；后续记录提交只更新中文文档，不改代码 |
| Q15 Codex 安全扫描 | PENDING（待完成） | GitHub 扫描状态未启动；本机 `codex exec --sandbox read-only` 未产出结论并被中断。聚焦源代码审查无可执行发现，但不能替代 Q15 扫描；合并前仍需完成 |

## PR #21：第四轮复核的 URI 错误类型补强

日期：2026-11-26。完整分支复核指出，`_reference_base_uri()` 调用 `urljoin()` 时若遇到格式错误的 URI（统一资源标识符），Python 可能抛出 `ValueError`（值错误），而调用点位于引用解析的异常映射之前。当前开发依赖的 `FormatChecker`（格式检查器）会先拒绝此类 `$ref`；为确保没有可选 URI 格式检查器时也遵守错误类型契约，新增回归用例模拟该配置。

### RED：复现

- 新用例临时关闭 Draft 2020-12（JSON Schema 数据结构标准版本）校验器的 `FORMAT_CHECKER`，再加载包含 `$ref: "https://[::1"` 的 Schema。旧代码在 URI 基址计算处直接抛出 `ValueError: Invalid IPv6 URL`，没有返回 `SchemaRegistryError`（注册表错误）。

### GREEN：修复

- `_reference_base_uri()` 捕获 URI 基址计算的 `ValueError`，转换为 `SchemaRegistryError("schema-reference-unresolved:<reference>")` 并保留原始异常链。调用方仍失败关闭。
- 修复提交：`8ad7683ce0b9e17d1f93c0e7e32e33262b988c2f`。

### VERIFY：修复验证

环境：macOS；Python 3.12.16；固定依赖位于 `/private/tmp/bugmaster-provenance-test-deps`。

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 新增回归用例 RED | `test_malformed_reference_uri_is_reported_as_registry_error`，模拟无 URI 格式检查器 | 修复前 FAIL：`ValueError: Invalid IPv6 URL` |
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，42/42 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-pr21-uri-normalization.coverage PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，681/681 |
| 行 / 分支覆盖率 | `python3.12 -m coverage report -m --fail-under=100` | PASS，3358/3358 语句、1218/1218 分支，均 100% |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q` | PASS，134/134、1/1 |
| Diff 空白检查 | `git diff --check` | PASS |
| 修复提交的 Q15 Codex 代码扫描 | `PYTHONPATH=/private/tmp/bugmaster-provenance-test-deps codex review --commit 8ad7683ce0b9e17d1f93c0e7e32e33262b988c2f` | PASS；针对修复提交无可执行发现；PR 先前完整代码扫描仍对应修复前的 PR 头 |
| Q15 Codex 安全扫描 | 当前提交 | PENDING（待完成）；合并前仍需获得扫描结论 |

## PR #21（拉取请求 #21）：最终复核、全量验证与 Q15 扫描（2026-12-01）

本节取代上文“Q15 扫描待完成”及“依赖缺失、全量门禁未验证”的当前状态。代码与测试提交：`2b73655dde5efbff7c08ffb485289e874a111276`；验证环境：macOS、Python 3.12.16，依赖为 `jsonschema[format-nongpl]==4.26.0` 与 `coverage==7.13.3`，安装在 `/private/tmp/bugmaster-final-verification-deps`。

### 本轮实现与审查范围

- Skill（技能）来源树在打包前拒绝符号链接、目录联接、越出可信根目录的路径以及 Linux 嵌套挂载点；`/proc/self/mountinfo`（当前进程挂载信息）解析失败时按失败关闭处理。
- 新清单使用 `posix-v1`（POSIX 路径格式版本）；旧清单兼容路径只在无规范化冲突时尝试反斜杠转换。输出替换前校验文件摘要与目录清单，未标记或被修改的目录拒绝覆盖；新包先在暂存目录完整生成，再替换旧包并在失败时恢复。
- 增加路径越界、符号链接/目录联接、挂载信息解析、旧清单兼容、特殊文件和输出恢复等回归用例。

### VERIFY（验证）：最终验证结果

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| Python 3.12 全量单测与覆盖采集 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS（通过），712/712 |
| 代码行与分支覆盖率 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m coverage report -m --fail-under=100`，结果文件 `coverage.json` | PASS（通过），3510/3510 语句、1286/1286 分支，均 100%，无排除项 |
| 契约 / 安全测试 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 -m unittest discover -s tests/contracts -q`；同环境运行 `python3.12 -m unittest discover -s tests/security -q` | PASS（通过），134/134、1/1 |
| 目录、基准清单结构、品牌检查 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps python3.12 scripts/validate_catalog.py`；同环境运行 `scripts/validate_benchmark.py`、`scripts/check_branding.py` | PASS（通过）；只验证基准清单结构，未执行基准场景 |
| Python 3.9.6 兼容路径 | `python3.9 -m unittest tests.unit.test_script_tools -q`；独立包契约测试 | PASS（通过），46/46、1/1 |
| 代码审查 | `codex review --uncommitted`，审查对象与提交 `2b73655` 内容一致 | PASS（通过）；无可执行缺陷；46 项脚本定向测试及 `git diff --check` 通过 |
| Q15 Codex 安全扫描（自动化安全审查） | 已完成 PR（拉取请求）基线扫描；随后对即将纳入提交 `2b73655` 的未提交代码/测试差异作只读聚焦扫描，覆盖挂载点解析、符号链接/目录联接、路径格式和暂存替换 | PASS（通过）；无可执行安全发现 |
| GitHub Actions（GitHub 自动化工作流） | 旧 PR 头 `c3c6b183` 的运行 `45773131117` | FAIL（失败），因当时覆盖率低于 100%；修复后新提交尚待推送触发远端 CI（持续集成） |
| Release Gate（发布门禁） | 当前发布条件 | NO-GO（暂不发布）：功能清单未冻结、业务执行覆盖未超过 60%、核心场景缺少实际执行证据 |

### 安全与兼容范围

- Q15 结果是 Codex 对源码的自动化静态安全审查，不等于独立真人安全审查或完整渗透测试。PR 保持开放，由项目负责人最终确认并手动合并。
- Windows Python 3.12 以下没有 `Path.is_junction()`（路径目录联接检测）接口；实现会失败关闭，因此该环境无法构建 Skill 包。POSIX 路径中的字面反斜杠在 Windows 上不能保证往返还原；仓库内未发现依赖这类路径的消费者。
- Linux 挂载信息解析由单元测试夹具覆盖；本机是 macOS，未在真实 Linux 环境验证 `/proc/self/mountinfo` 集成路径。macOS 构建不枚举原生挂载点；若未来需要在可被不可信嵌套挂载影响的环境构建，应补充该平台的边界验证。
- 50 个基准场景未执行；本地静态检查、远端 CI、真实基准执行和发布批准分别记录，不相互替代。

## PR #21：Linux 覆盖率修复与远端门禁复验（2026-12-01）

最终代码与测试头提交：`eefbc8b5d509de47b431e9e374c1c22c9dd1b040`。上一轮 GitHub Actions（GitHub 自动化工作流）第 143 次运行通过了测试和覆盖率采集，但在覆盖率断言处失败：Linux runner（Linux 执行环境）未执行 `_linux_mount_points()` 的非 Linux 返回分支，缺失行为行 `scripts/build_standalone.py:43`。macOS 本机已执行该分支，因此本机覆盖率为 100%，而 Linux 单独采集时为 99%。

### 修复与验证

- 只新增 `test_linux_mount_point_scan_skips_non_linux_platforms`，通过模拟 `sys.platform="darwin"` 覆盖既有非 Linux 分支；生产代码未修改。
- 新用例单独运行：PASS（通过），1/1；全量单测与覆盖采集：PASS（通过），713 项均通过；覆盖率 JSON（数据交换格式）文件位于 `/private/tmp/bugmaster-pr21-platform-coverage.json`。
- 本机结果：3510/3510 代码语句、1286/1286 分支，覆盖率均为 100%；无遗漏行、无部分覆盖分支。
- Codex Code Review（Codex 代码审查）检查该单测改动：无可执行问题；该 4 行测试差异不改变生产行为。`git diff --check` 通过。

### GitHub Actions（GitHub 自动化工作流）第 144 次运行

| 检查 | 结果 |
|---|---|
| 环境 | Ubuntu 26.04、Python 3.12.16 |
| 全量单测 | PASS（通过），713 项，其中 4 项按条件跳过；覆盖采集阶段也执行 713 项 |
| 契约 / 安全测试 | PASS（通过），134/134、1/1 |
| 行 / 分支覆盖率 | PASS（通过），3510/3510 语句、1286/1286 分支，均 100%；显式 100% 行覆盖断言通过 |
| 目录、基准清单结构、品牌检查 | PASS（通过）；仅验证基准清单结构，50 个基准场景未执行 |
| 工作流结论 | PASS（通过），运行 ID：`46581134834`；PR 头 `eefbc8b5d509de47b431e9e374c1c22c9dd1b040` |

该 CI（持续集成）runner（执行环境）实际运行技能包构建测试并读取 `/proc/self/mountinfo`；嵌套挂载点拒绝行为仍由模拟挂载点的单元测试覆盖，没有在 runner 上创建真实嵌套挂载。Q15 Codex 安全扫描的生产代码范围与提交 `2b73655` 一致；`eefbc8b` 只增加跨平台覆盖单测，代码审查无发现。截至本段记录完成时，PR 仍开放，等待项目负责人最终确认并手动合并；合并后状态见文末。

## 合并后状态（2026-12-01）

上文“PR 仍开放”是合并前的状态快照，现由本节更新。PR [#21](https://github.com/naodeng/bugmaster/pull/21) 已于 2026-12-01 合并，合并提交为 `b8f77bce62040336649bb56b1448fc06b94af978`。最终 PR 头 `858d6058cc4fcb22dd26e7348739cfec31afddba` 的 GitHub Actions #145 通过；713 项单测（4 项按条件跳过）、134 项契约测试、1 项安全测试和 100% 行/分支覆盖（3510/3510、1286/1286）均有验证记录。PR 正文记载 Q15 Codex 代码/安全扫描无可执行发现；2026-12-01 回查到的 GitHub 代码审查回执对应 `4bd291a1d5842ca9db678d0c01f49f69640938b9`，安全审查回执对应 `4a4c46d9a4d8818f07086c137996c50ac3afe3be`，本地开发记录中的聚焦安全扫描对应 `2b73655dde5efbff7c08ffb485289e874a111276`，都早于最终 PR 头。现有回执未能证明扫描针对 `858d605`；这不证明扫描没有发生，但按 ADR-015 不将最终 head 的 Q15 扫描标为已核实。50 个基准场景仍未执行；完整产品仍为 Release No-Go（暂不发布）。

## PR #21 合并后代码审计复核（2026-12-01）

PR #21 最终 head `858d6058cc4fcb22dd26e7348739cfec31afddba` 与合并提交 `b8f77bce62040336649bb56b1448fc06b94af978` 的 Git tree 相同。Codex 复核该最终源码树相对 PR 基线 `42f9b5db5a2085fb6ce4e8c1f2db4582389179ef` 的代码，发现以下四项 P2；新增回归用例均在生产修复前运行失败：

1. 等价 URI（统一资源标识符）别名指向带嵌套 `$id` 的 Schema（数据结构规则）时，加载期用规范 URI（统一资源标识符）检查相对引用，而运行时仍沿用别名基准，造成 `is_valid()` 对合法输入抛出 `Unresolvable`。
2. 嵌套 Schema 声明 Draft 7（旧版 JSON Schema 标准）时，`dependencies`（依赖规则）的部分子规则可能未进入引用闭包扫描，未注册引用延迟到运行时才失败。
3. 顶层 Schema 保留 `required: ["schemaVersion"]` 但删去 `type: object` 时，JSON Schema 会对数字等非对象输入忽略 `required`，因此输入可绕过版本约束。
4. URI 中的空查询标记 `?` 经解析器规范化后与无查询地址混同，可能将引用解析到不同 `$id` 的 Schema。

### 修复与验证

- 先增加四项缺陷回归（嵌套资源锚点别名、非 2020-12 嵌套方言、缺少对象根类型、空查询 URI），初次 46 项注册表测试中四项均失败或报错；随后把空查询 `$id` 与空查询引用拆成两个独立用例。修复后定向套件共 47 项。
- 修复后定向注册表单测：PASS，47/47。
- 全量单测与覆盖采集：PASS，718/718；行覆盖 3517/3517、分支覆盖 1290/1290，均 100%，无未覆盖行或部分分支。
- 契约测试、安全测试：PASS，134/134、1/1；`validate_catalog.py`、`check_branding.py` 和基准清单结构检查均通过。50 个基准场景仍未执行。
- `quality_gate.py --mode check`：NO-GO（预期），原因是功能清单未冻结、功能执行覆盖不足及核心 Happy/Negative/Edge（成功/失败/边界）场景证据缺失；与本地单元代码覆盖率门禁分开记录。
- 原四项合并后缺陷及本节复核新发现的两个问题已在 `44acae8` 修复并提交到 `develop`。Q15 Codex 代码/安全扫描仍须针对最终 PR head 完成；准确回执将在 PR 证据中记录，之后由项目所有者审阅和手动合并。

## 补充修复与单元行覆盖门槛调整（2026-12-01）

实现提交：`44acae8`（`fix: align schema registry and quality gate rules`）。开发环境：macOS、Python 3.12.16；固定验证依赖 `jsonschema[format-nongpl]==4.26.0` 和 `coverage==7.13.3`，位于 `/private/tmp/bugmaster-final-verification-deps`。

### RED：复现复核问题

- 针对 PR #21 合并后复核发现的四项 P2，先写回归用例：首次 46 项注册表测试中四项均失败或报错，再将空查询 `$id` 与引用拆分为独立用例。
- 对提交 `34d647a` 的 Codex 代码扫描又发现动态锚点可能将合法相对引用按错误 URI 基准检查，以及等价 Draft 2020-12 空片段方言 URI 被字符串比较拒绝。新动态锚点用例在修复前以 `schema-reference-unresolved:child.json` 失败；根/嵌套 `.../schema#` 两个方言用例在修复前均以 `schema-draft-unsupported` 失败。
- 按项目所有者指示把单元**行覆盖率**门槛调为至少 85%。更新后，覆盖率函数与 CI 工作流测试在旧的 100% 断言下失败，证明两个门禁都需要同步。

### GREEN：最小实现

- 嵌套与顶层 `$schema` 通过现有 URI 规范化规则识别 Draft 2020-12 等价写法；非该方言以及空查询写法仍拒绝。
- `$dynamicRef` 的闭包扫描按动态解析选中资源的 `$id` 继续计算基准；普通引用和 JSON Pointer 继续使用各自的运行时基准。
- 把空查询引用拒绝移到 URI 解析 `try` 之外，避免 `SchemaRegistryError` 因继承 `ValueError` 被重复包装。
- `scripts/quality_gate.py` 与 `.github/workflows/contract.yml` 使用整数交叉相乘检查 `covered_lines / num_statements >= 0.85`；`.github/pull_request_template.md` 同步显示 85% 行覆盖门槛和独立分支覆盖报告。业务功能 >60% 与核心三类场景门禁不变。

### REFACTOR：结构复核

- 方言识别复用 `_schema_id_key()` 现有的协议/主机规范化和默认端口处理；不增加依赖。
- 动态锚点分支只使用解析结果的资源 ID 推导基准，不读取 `referencing.Resolver` 私有属性；保持 Pointer 专用跟踪器和现有引用闭包流程。

### VERIFY：最终验证

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，50/50 |
| 85% 门槛与 CI 断言 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/contracts -p test_quality_gate.py -q`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_script_tools.py -q` | PASS，5/5、47/47；84% 拒绝、85% 接受，空分母拒绝 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-develop-final.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，721/721 |
| 行与分支覆盖 | `COVERAGE_FILE=/private/tmp/bugmaster-develop-final.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage json -o /private/tmp/bugmaster-develop-final-coverage.json`；读取 JSON 中 `totals.covered_lines / num_statements` 与 `covered_branches / num_branches` | 行 3524/3527（99.91%）；分支 1293/1294（99.92%），分别报告，均高于新行覆盖门槛 |
| 契约 / 安全测试 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/contracts -q`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/security -q` | PASS，134/134、1/1 |
| 目录、基准清单结构、品牌检查 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/validate_catalog.py`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/validate_benchmark.py`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/check_branding.py` | PASS；50 个基准场景未执行 |
| 业务质量门禁 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-develop-final-coverage.json` | NO-GO（预期）：功能清单未冻结、实测功能覆盖不足、核心 Happy/Negative/Edge 证据缺失；单元行覆盖门禁已通过 |
| Diff 检查 | `git diff --cached --check` | PASS |
| Q15 代码/安全扫描 | 最终 PR head | 准确 commit SHA 与扫描回执记录在 PR 证据中；本表不维护易变的扫描状态 |

当前完整产品仍为 Release No-Go；本地基准结构检查不代表 50 个场景已运行。Codex 扫描不代表独立真人安全审查或完整渗透测试。

## 动态锚点运行时基址一致性修复（2026-12-01）

最终复核发现：闭包扫描对注册表深拷贝中的相对嵌套 `$id` 进行了绝对化，但 `get_schema_validator()` 仍把原始 Schema（数据结构规则）传给校验器。动态锚点选择资源的顺序变化时，运行时可能把 `a/a.json` 相对拼接到错误基准，令后续 `child.json` 解析失败。后续代码审查又发现，直接共用注册表副本会让被引用的 `const` 字面值受到 `$id` 改写；等价方言 URI 在根校验器构造时也需要规范化；URI 别名和 `$ref` 动态锚点都必须按实际解析基址检查传递引用。

### RED：确定性复现

- 为动态引用回归用例增加校验器 Schema 内容断言，要求嵌套 `$id` 为 `https://example.test/a/a.json`。修复前该断言失败，实际内容仍为相对地址 `a/a.json`。
- 完整单测在 `PYTHONHASHSEED=0` 下复现运行时错误 `Unresolvable: child.json`；其他哈希种子有时通过，确认原测试未固定导致错误的运行时 Schema 状态。
- 初始动态基址回归命令：`PYTHONHASHSEED=0 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k dynamic_reference_uses_resolved_dynamic_scope_base_uri -v`；修复前 FAIL，运行时 `$id` 为 `a/a.json`。
- 等价根/嵌套方言回归在提交 `f7b816f` 的代码上失败：`UnknownDialect: HTTPS://JSON-SCHEMA.ORG:443/draft/2020-12/schema`。执行命令：`PYTHONHASHSEED=0 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k equivalent_2020_dialect_is_canonicalized_for_runtime_validator -v`。
- URI 别名下无锚点 `$dynamicRef` 的传递 `$ref` 用例在修复前以 `Unresolvable: c.json` 失败。执行命令：`PYTHONHASHSEED=0 PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k dynamic_reference_without_anchor_keeps_alias_runtime_base -v`。
- `const` 字面值回归以 `f7b816f` 的 `schema_registry.py` 临时模块运行时失败：校验器中的字面 `$id` 从 `nested.json` 被改为 `https://example.test/nested.json`。复现环境：Python 3.12.16、`jsonschema[format-nongpl]==4.26.0`、`referencing==0.37.0`；被测用例为 `test_pointer_reference_does_not_change_const_literal_schema_data`。

### GREEN：独立副本保持有效基址一致

- 注册表保留独立工作副本供闭包发现；`get_schema_validator()` 使用另一份仅沿 Draft 2020-12 子规则位置规范化嵌套 `$id` 的副本。两边使用相同的有效绝对基址，注册表引用处理不会改写运行时根 Schema 中的 `const` 字面值。
- 在构造 `Resource` 前把等价 Draft 2020-12 方言 URI 规范化成标准 URI；动态锚点只在解析结果确为对应 `$dynamicAnchor` 时按所选资源 ID 计算基址，普通资源/锚点保持解析器的精确别名基址。该规则同时适用于 `$ref` 与 `$dynamicRef`。
- Schema 文件读入内容仍不被修改；不新增依赖、不读取 Resolver（引用解析器）私有状态，也不改变记录字段或授权边界。

### VERIFY：结果

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 动态锚点基址稳定性 | `for seed in 0 1 2 3 4 5 6 7 8 9 10 11; do PYTHONHASHSEED=$seed PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k references_to_dynamic_anchor_use_resolved_scope_base_uri -q || exit 1; done` | PASS，12/12 个哈希种子；每次同时覆盖 `$ref` 与 `$dynamicRef` 动态锚点 |
| 方言、URI 别名、`const` 字面值回归 | 分别以 `-k equivalent_2020_dialect_is_canonicalized_for_runtime_validator`、`-k dynamic_reference_without_anchor_keeps_alias_runtime_base`、`-k pointer_reference_does_not_change_const_literal_schema_data` 运行 Schema 注册表单测 | PASS，3/3；修复前错误分别为 `UnknownDialect`、`Unresolvable: c.json`、字面 `$id` 被改写 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-develop-w1-final-v4.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，724/724；覆盖 JSON（数据交换格式）位于 `/private/tmp/bugmaster-develop-w1-final-v4-coverage.json` |
| 行 / 分支覆盖率 | 读取上述覆盖 JSON 的 `totals` | PASS，行 3549/3554（99.86%），分支 1309/1312（99.77%）；85% 单元行覆盖门槛通过 |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q`，均使用固定验证依赖目录 | PASS，134/134、1/1 |
| 目录、基准清单结构、品牌和差异格式 | `scripts/validate_catalog.py`、`scripts/validate_benchmark.py`、`scripts/check_branding.py`、`git diff --check` | PASS；仅验证基准清单结构，50 个场景未执行 |
| 业务质量门禁 | `python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-develop-w1-final-v4-coverage.json` | NO-GO（预期）：功能清单未冻结、功能执行覆盖不足、核心 Happy/Negative/Edge（成功/失败/边界）证据缺失；输出不含单元行覆盖不足，85% 行覆盖门槛已通过 |
| 实现提交 | 第一轮动态基址修复；最终复核修复 | `0995157f9c96ce7d9cf810a9e426acd39856bc22`；`b7500441e0843c612c713c16ce6b9f5ba839eb8b` |
| Q15 Codex 代码与安全扫描 | 最终 PR head | 精确提交 SHA、扫描结果与回执记录在本切片 PR 说明中；扫描完成前不开放 PR |

## 跨文件指针引用与字面值隔离修复（2026-12-01）

最终 Q15 代码与聚焦安全复核在提交 `1abaa591446d0fb59ec35abcd08d27017b2153e8` 上发现同一问题：跨文件引用通过 JSON Pointer（JSON 指针）指向另一份 Schema（数据结构规则）`const` 中的对象时，`resolved.contents` 与注册表中的字面值是同一对象。若其中 `$schema` 写成等价但非标准拼写，闭包扫描的方言规范化会就地改写该对象，导致运行时 `const` 拒绝原值。修复保持局部；不改变引用授权或网络解析边界。

### RED：固定跨文件回归

- 新增 `test_cross_schema_pointer_reference_does_not_change_const_dialect_literal`：根 Schema 通过 `$ref` 引用子 Schema；子 Schema 的 `const` 保存等价方言 URI 字面对象，并以两个 JSON Pointer 分别校验字面对象及把该对象当作 Schema 的引用目标。
- 修复前执行 `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k cross_schema_pointer_reference_does_not_change_const_dialect_literal -v`，失败：`AssertionError: False is not true`。复现环境为 macOS、Python 3.12.16、`jsonschema[format-nongpl]==4.26.0`、`referencing==0.37.0`。
- 最终代码与安全复核在 `79700b6848bc576c69dc2ce82ee71addb0b91c9e` 又发现，若无条件复制所有未登记的 Pointer（指针）目标，指向已有嵌套 `$id` 的普通 Schema 子规则会重复登记。新增 `test_pointer_reference_to_schema_subresource_does_not_duplicate_nested_ids`；修复前执行 `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k pointer_reference_to_schema_subresource_does_not_duplicate_nested_ids -v`，以 `SchemaRegistryError: schema-id-duplicate` 失败。

### GREEN：隔离指针目标副本

- 登记原始 Schema 子规则对象身份；原本位于普通数据位置（如 `const` 或 `default`）且未登记的指针目标才深拷贝并做 Draft 2020-12 方言规范化。闭包扫描不会改写注册表中供运行时 `const` 校验使用的字面数据，也不会重复登记已存在的嵌套资源。
- 按原目标对象身份和解析得到的有效 URI 基准缓存该指针资源副本，避免递归指针每次产生新对象，破坏闭包扫描的终止性。已处于 Schema 子规则位置的目标复用原资源树，避免重复注册其嵌套 `$id`。

### REFACTOR：保留递归闭包语义

- 方言规范化仍只沿 JSON Schema 子规则位置遍历；隔离仅用于普通数据位置的指针目标，不改变普通 URI、动态锚点或别名解析。
- 定向注册表套件同时覆盖递归引用终止和已有嵌套资源不重复登记；没有新增依赖或对外接口。

### VERIFY：修复后结果

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 新增指针字面值回归 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k cross_schema_pointer_reference_does_not_change_const_dialect_literal -v` | PASS，1/1；修复前失败 |
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，55/55，含递归引用闭包终止与已有嵌套资源不重复登记回归 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-w1-fix.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，726/726 |
| 行 / 分支覆盖率 | `COVERAGE_FILE=/private/tmp/bugmaster-w1-fix.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage json -o /private/tmp/bugmaster-w1-fix-coverage.json`；读取 JSON `totals` | PASS，行 3562/3567（99.86%），分支 1316/1320（99.70%）；行覆盖门槛为至少 85% |
| 契约 / 安全测试 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/contracts -q`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/security -q` | PASS，134/134、1/1 |
| 目录、基准清单结构与品牌 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/validate_catalog.py`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/validate_benchmark.py`；`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/check_branding.py` | PASS；仅检查 50 个基准场景清单结构，没有执行场景 |
| 业务质量门禁 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-w1-fix-coverage.json` | NO-GO（预期）：功能清单未冻结、实测功能覆盖不足、核心成功/失败/边界证据缺失；没有单元行覆盖不足原因 |
| 差异格式 | `git diff --check` | PASS |
| Q15 Codex 代码 / 聚焦安全扫描 | 最终 PR head | 扫描结果和精确提交 SHA 记录在 PR 说明后再开放 PR；Codex 审查不是独立真人安全审查 |

完整产品仍为 Release No-Go；50 个基准场景尚未执行。

## 重叠指针目标与运行时引用基址修复（2026-12-02）

对上一轮提交 `bb2b18fc8b41b12addb3a939909c41e2a369e9cd` 的最终 Codex 代码复核和聚焦安全复核发现：多个 JSON Pointer（JSON 指针）指向同一数据字面值或其子对象时，副本可能被分别注册，造成等价 URI 别名失败或嵌套 `$id` 重复；另外，`jsonschema` 运行时在 `if` 子规则和跨资源 `$dynamicRef`（动态引用）下可能沿用调用方基址，与闭包扫描采用的目标基址不一致。

### RED：固定复核发现

- `test_equivalent_pointer_target_alias_reuses_data_target_copy` 复现同一 `default` 字面对象分别通过普通 URI 与等价主机大小写/默认端口 URI 引用时，原始缓存键不一致并触发 `schema-id-duplicate`。将缓存键改为规范化 URI 后该回归通过。
- `test_overlapping_pointer_targets_reuse_nested_data_resources` 与 `test_overlapping_pointer_targets_reuse_copied_nested_resources` 固定整棵字面值树和嵌套资源被多个指针覆盖的场景。修复前深层重叠用例以 `SchemaRegistryError: schema-id-duplicate` 失败。
- `test_conditional_subschema_relative_reference_uses_its_id_base` 构造 `if` 子规则声明相对 `$id`，并让子规则引用与父基址下同名但约束相反的 Schema。修复前实例被错误判为有效（父基址资源被运行时选中）。
- `test_dynamic_anchor_subschema_keeps_target_resource_base` 让另一资源通过 `$dynamicRef`（动态引用）选中无独立 `$id` 的动态锚点子规则；目标资源和调用方各有不同约束的 `child.json`。修复前目标资源约束未生效，实例被错误判为无效。
- 两项运行时基址回归分别执行：`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -k conditional_subschema_relative_reference_uses_its_id_base -v` 与相同命令将 `-k` 值替换为 `dynamic_anchor_subschema_keeps_target_resource_base`；修复前均 FAIL。

### GREEN：共享副本并固定运行时基址

- 指针副本缓存使用规范化的有效 URI；同一数据树下的子资源也写入缓存，确保父指针和子指针复用对应副本。对于同一有效基址下的重叠目标，深拷贝（deep copy，递归复制）共用复制记忆表，避免处理顺序不同导致子资源重新生成并重复注册。
- 构造运行时 Schema（数据结构规则）副本时，沿每个规则的有效 `$id` 基址把相对 `$ref`（引用）和 `$dynamicRef`（动态引用）解析为绝对 URI。该副本与闭包扫描采用同一基址；原始 `const`/`default` 字面数据仍保持不变。
- 未改变授权、远程获取边界、记录格式或依赖；URI 别名仅按已有规范化规则处理协议、主机大小写和默认端口。

### VERIFY：修复后验证

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| Schema 注册表定向单测 | `PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_schema_registry.py -q` | PASS，60/60 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-develop-w1-final-v6.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，731/731 |
| 行 / 分支覆盖率 | 从 `/private/tmp/bugmaster-develop-w1-final-v6-coverage.json` 读取 `totals` | PASS，行 3575/3580（99.86%）；分支 1325/1328（99.77%）；分别报告，行覆盖超过 85% 门槛 |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q`，使用固定验证依赖目录 | PASS，134/134、1/1 |
| 目录、基准清单结构与品牌 | `scripts/validate_catalog.py`；`scripts/validate_benchmark.py`；`scripts/check_branding.py`，使用固定验证依赖目录 | PASS；50 个基准场景只检查清单结构，未执行 |
| 业务质量门禁 | `python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-develop-w1-final-v6-coverage.json` | NO-GO（预期）：功能清单未冻结、实测功能覆盖不足、核心成功/失败/边界证据缺失；行覆盖门禁已通过 |
| 差异格式 | `git diff --check` | PASS |
| Q15 Codex 代码 / 聚焦安全扫描 | 最终 PR head | `bb2b18f` 扫描发现已修复；最终提交 SHA 与精确扫描结果须在 PR 说明中记录后再开放 PR |

完整产品仍为 Release No-Go；本次不代表 50 个基准场景已执行，也不代表独立真人安全审查或完整渗透测试。

## 85% 覆盖率门禁拒绝无效计数（2026-12-02）

Codex 代码审查针对提交 `ca8793b` 发现 P2：行覆盖率门禁只比较比例，没有验证报告计数是否可能；损坏或伪造的 `coverage.json` 若声称覆盖行数大于语句总数（例如 100/1），本地质量门禁和 CI 都会错误放行。该输入是通过命令行参数提供的质量证据，必须在使用比例前 fail-closed（遇到无效数据即拒绝）。

### RED：复现不可能的覆盖报告

- 新增 `test_quality_gate_rejects_invalid_coverage_counts`，覆盖 `100/1`、负覆盖行、零语句分母和字符串计数。修复前 `100/1` 被接受，负覆盖行和零分母没有被识别为无效；字符串计数触发 `TypeError`，未返回明确门禁原因。
- 在 `test_contract_workflow_rejects_empty_or_incomplete_coverage` 中增加 CI 子进程回归。修复前 `run_gate(100, 1)` 和布尔计数 `run_gate(True, 1)` 都以退出码 0 放行。
- RED 命令：`PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests/unit -p test_script_tools.py -k invalid_coverage_counts -v`；CI 回归用同一环境运行 `python3.12 -m unittest discover -s tests/contracts -p test_quality_gate.py -k contract_workflow -v`。修复前均 FAIL（用例完整结果含预期失败/类型错误）。

### GREEN：先验证计数，再比较比例

- `scripts/quality_gate.py` 只接受对象形状的报告、对象形状的 `totals`、严格整数计数、正的语句总数及 `0 <= covered_lines <= num_statements`；其余均返回 `unit-line-coverage-report-invalid`，不参与百分比比较。
- `.github/workflows/contract.yml` 的 CI（持续集成）覆盖率断言同步拒绝非整数、零分母和超范围计数；85% 整数交叉相乘阈值保持不变。

### REFACTOR：统一两处门禁边界

- 本地门禁与 CI 使用相同计数不变量；不新增依赖，不改变行覆盖率的 85% 门槛、分支覆盖报告或业务功能门禁。

### VERIFY：修复后验证

| 检查 | 命令 / 范围 | 结果 |
|---|---|---|
| 覆盖门禁定向单测 | `python3.12 -m unittest discover -s tests/unit -p test_script_tools.py -k quality_gate -q`，使用固定验证依赖目录 | PASS，4/4；包含无效计数、84% 拒绝与 85% 接受 |
| CI 覆盖门禁契约测试 | `python3.12 -m unittest discover -s tests/contracts -p test_quality_gate.py -q`，使用固定验证依赖目录 | PASS，5/5；100/1 与布尔计数非零退出 |
| 全量单测与覆盖采集 | `COVERAGE_FILE=/private/tmp/bugmaster-develop-w1-final-v7.coverage PYTHONPATH=/private/tmp/bugmaster-final-verification-deps PYTHONDONTWRITEBYTECODE=1 python3.12 -m coverage run --branch --source=bugmaster_core,scripts -m unittest discover -s tests/unit -q` | PASS，732/732 |
| 行 / 分支覆盖率 | 从 `/private/tmp/bugmaster-develop-w1-final-v7-coverage.json` 读取 `totals` | PASS，行 3578/3584（99.83%）；分支 1328/1332（99.70%）；行覆盖高于 85% 门槛 |
| 契约 / 安全测试 | `python3.12 -m unittest discover -s tests/contracts -q`；`python3.12 -m unittest discover -s tests/security -q`，使用固定验证依赖目录 | PASS，134/134、1/1 |
| 目录、基准清单结构与品牌 | `scripts/validate_catalog.py`；`scripts/validate_benchmark.py`；`scripts/check_branding.py`，使用固定验证依赖目录 | PASS；50 个基准场景只检查清单结构，未执行 |
| 业务质量门禁 | `python3.12 scripts/quality_gate.py --mode check --coverage /private/tmp/bugmaster-develop-w1-final-v7-coverage.json` | NO-GO（预期）：功能清单未冻结、实测功能覆盖不足、核心场景证据缺失；85% 行覆盖检查通过 |
| 最终 Q15 代码 / 聚焦安全扫描 | 最终 PR head | 必须对包含该修复的精确 SHA 完成；扫描回执和 SHA 写入 PR 说明后再开放 PR |

这项 Codex Q15 复核不是独立真人安全审查；本切片也没有执行 50 个基准场景。
