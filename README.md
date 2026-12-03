# AI 采纳率面板聚合接口

运营管理平台 · 管理驾驶舱的 AI 采纳率聚合接口（工单 S3-DASH-015）。

按 AI 功能（知识问答、智能客服、供需抽取、匹配推荐）输出采纳数、采纳率、修改幅度中位数、
驳回原因分布与近 6 个月趋势；知识问答另给拒答率与有用率，智能客服另给升级人工率；
采纳率连续 2 个月低于阈值的功能带 `flag=low_adoption` 标记。

> 仓库内全部数据为虚构测试数据，不含任何真实企业名称或个人信息。

## 目录

| 路径 | 说明 |
| --- | --- |
| `app/` | 应用代码（接口、口径库、缓存、权限、上游客户端） |
| `app/caliber/` | 口径库：指标编码、计算函数注册表、阈值配置 |
| `app/upstream/` | 上游客户端（S5-GW / S3-KB / S3-MATCH），含 mock 与 http 两套实现 |
| `app/cache/` | 缓存后端（内存 / Redis），键规则一致、可替换 |
| `data/mock/` | 虚构数据集（复核记录、问答日志） |
| `scripts/` | 数据集生成、证据采集、反向对照、OpenAPI 导出 |
| `tests/` | 测试用例（AC1 / AC2 / AC3 + 信封、权限、缓存、口径库） |
| `docs/checks/` | 机读证据：`ac-states.log`、用例日志、接口响应快照、反向对照记录 |
| `docs/openapi/` | OpenAPI 完整文档与接口片段 |

## 依赖

- Python 3.11+
- 运行期：`fastapi`、`uvicorn`、`pydantic`、`httpx`、`redis`（Redis 为可选缓存后端）
- 开发期额外需要：`pytest`（见 `requirements-dev.txt`）

安装：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

不依赖数据库、消息队列或外部账号；默认使用仓库内的 mock 夹具即可跑通全部用例。

## 运行

```bash
uvicorn app.main:app --port 8000
```

启动后访问 `/docs` 可查看交互式接口文档（服务默认监听本机回环地址，端口 8000）。

示例请求（需带主体标识头）：

```bash
curl -H "X-Actor-Id: actor-ops" \
  "http://<服务地址>:8000/api/dash/ai-adoption?site_id=site-001&period=2026-06"
```

## 测试

```bash
python -m pytest -q
```

预期输出结尾为全绿汇总行。仓库内已附一份实跑记录：`docs/checks/pytest-run.log`。

其它可复跑的脚本：

| 命令 | 作用 | 产出 |
| --- | --- | --- |
| `python scripts/gen_mock_data.py` | 重新生成虚构数据集 | `data/mock/*.json` |
| `python scripts/collect_evidence.py` | 跑用例并采集实测证据 | `docs/checks/` |
| `python scripts/negative_control.py` | 注入缺陷验证用例会变红 | `docs/checks/negative-control.log` |
| `python scripts/export_openapi.py` | 导出 OpenAPI 文档 | `docs/openapi/` |

## 口径库

指标按**编码**取数：业务代码不内嵌计算公式，一律通过口径库注册的计算函数出数。
注册表在 `app/caliber/metrics.py`，阈值与功能来源在 `app/caliber/config.json`。

| 编码 | 含义 | 适用范围 |
| --- | --- | --- |
| `AI_OUTPUT_COUNT` | 输出数 | 全部功能 |
| `AI_ADOPTED_COUNT` | 采纳数 | 全部功能 |
| `AI_ADOPTION_RATE` | 采纳率 | 全部功能 |
| `AI_EDIT_RATIO_MEDIAN` | 修改幅度中位数 | 全部功能 |
| `AI_REJECTED_COUNT` | 驳回数 | 全部功能 |
| `AI_REJECTION_REASON_DIST` | 驳回原因分布 | 全部功能 |
| `AI_REFUSAL_RATE` | 拒答率 | 知识问答 |
| `AI_USEFUL_RATE` | 有用率 | 知识问答 |
| `AI_ESCALATION_RATE` | 升级人工率 | 智能客服 |

已注册编码可用接口自查：`GET /api/dash/ai-adoption/caliber`。

### 指标口径

- **采纳率** = 采纳数 / 输出数，保留 4 位小数；输出数为 0 时返回空值。
- **修改幅度** = 草稿与定稿的词元级编辑距离 / 草稿词元数；只统计已采纳且有定稿的输出。
- **修改幅度中位数** = 上述比例的中位数；偶数个样本取中间两个的均值。
- **驳回原因分布** = 按原因统计条数与占比，按条数降序排列，条数相同时按原因字典序排列。
- **拒答率** = 拒答条数 / 问答日志总条数；**有用率** = 有用条数 / 问答日志总条数。
- **升级人工率** = 升级到人工的条数 / 输出数。
- **低采纳标记**：以统计月份为终点向前回溯，采纳率**连续**低于阈值且连续月数达标时置 `flag=low_adoption`；
  遇到第一个不低于阈值或采纳率缺失的月份即停止计数。

## 上游对接点

依赖三个上游工单，默认使用**接口桩 / mock**先行，对接点与请求响应格式已固定如下，
上游就绪后把 `UPSTREAM_MODE` 设为 `http` 即可切换，无需改动业务代码。

| 来源 | 用途 | 对接点 |
| --- | --- | --- |
| S5-GW | AI 复核队列统计 | `GET <S5_GW_BASE_URL>/internal/ai-review/records?site_id=&periods=a,b,c` |
| S3-MATCH | 供需抽取与匹配推荐的复核记录 | `GET <S3_MATCH_BASE_URL>/internal/ai-review/records?site_id=&periods=a,b,c` |
| S3-KB | 知识库问答日志 | `GET <S3_KB_BASE_URL>/internal/kb/qa-logs?site_id=&periods=a,b,c` |

复核记录响应体：`{"items": [{output_id, site_id, feature_code, period, review_state,` `draft_text, final_text, rejection_reason, escalated, reviewed_at}]}`。

问答日志响应体：`{"items": [{log_id, site_id, feature_code, period, refused, useful, created_at}]}`。

其中 `review_state` 取 `adopted` / `rejected`；`escalated` 标记该条是否升级到人工处理。

mock 夹具位于 `data/mock/`，字段结构与上表一致；`MOCK_DATA_DIR` 可指定其它夹具目录。

### 上游不可用时的降级行为

任一上游不可用时，接口**仍返回 HTTP 200**，并在响应中标明缺失来源：

- `data_status`：整体状态，`complete` 或 `partial`；
- `missing_sources`：缺失来源编码、原因与受影响功能列表；
- `features[].missing_sources` 与 `features[].data_status`：按功能标注；
- 依赖缺失来源的指标置为空值，未受影响的指标照常返回。

降级结果**不写入缓存**，上游恢复后下一次请求即返回完整数据。

## 缓存

| 项 | 值 |
| --- | --- |
| 键规则 | `dash:ai-adoption:<口径库版本>:<site_id>:<period>` |
| TTL | 默认 60 秒（`DASH_AI_ADOPTION_CACHE_TTL_SECONDS` 可调） |
| 后端 | `CACHE_BACKEND=memory`（默认）或 `redis`（需 `REDIS_URL`） |

两种后端使用同一套键规则与 TTL，可直接替换；Redis 不可用时自动回退内存实现，读接口不因缓存故障失败。
口径库版本参与缓存键，口径或阈值变更后旧键自然失效。

## 权限

请求需带主体标识头 `X-Actor-Id`（头名可用 `ACTOR_HEADER` 覆盖）。
主体须对 `site_id` 有读权限，否则返回 HTTP 403、错误码 `40300`。

默认 `AUTH_MODE=mock`，账号表见 `app/security.py` 的 `MOCK_ACTORS`（全部为虚构主体）。
接入统一鉴权时设 `AUTH_MODE=real` 并提供 `PLATFORM_SIGNATURE_SECRET` 与 `PLATFORM_ACTOR_SIGNATURE` 环境变量；密钥只从环境变量读取，缺失时拒绝放行而不降级。

## 运行期配置

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `UPSTREAM_MODE` | `mock` | `mock` / `http`，选择上游客户端实现 |
| `MOCK_SOURCES_UNAVAILABLE` | 空 | 逗号分隔的来源编码，用于模拟上游不可用（如 `S5-GW,S3-KB`） |
| `MOCK_DATA_DIR` | `data/mock` | mock 夹具目录 |
| `CACHE_BACKEND` | `memory` | `memory` / `redis` |
| `REDIS_URL` | 空 | Redis 连接串 |
| `DASH_AI_ADOPTION_CACHE_TTL_SECONDS` | `60` | 缓存 TTL（秒） |
| `DASH_AI_ADOPTION_TREND_MONTHS` | `6` | 趋势覆盖月数 |
| `AI_ADOPTION_LOW_ADOPTION_RATE` | 空 | 低采纳阈值覆盖值，默认取口径库配置 |
| `AUTH_MODE` | `mock` | `mock` / `real` |
| `ACTOR_HEADER` | `X-Actor-Id` | 主体标识头名称 |
| `REQUEST_ID_HEADER` | `X-Request-Id` | 链路标识头名称 |
| `S5_GW_BASE_URL` | 空 | S5-GW 上游基址（`UPSTREAM_MODE=http` 时必需） |
| `S3_MATCH_BASE_URL` | 空 | S3-MATCH 上游基址 |
| `S3_KB_BASE_URL` | 空 | S3-KB 上游基址 |

## 验收对照

| 验收标准 | 用例 | 证据 |
| --- | --- | --- |
| 各功能采纳率与修改幅度中位数与手工计算一致 | `tests/test_ac1_manual_metrics.py` | `docs/checks/ac-states.log` |
| 连续 2 个月低于阈值的功能带 `low_adoption` 标记 | `tests/test_ac2_low_adoption_flag.py` | `docs/checks/ac-states.log` |
| 复核队列接口不可用时返回部分数据并标明缺失来源 | `tests/test_ac3_partial_data.py` | `docs/checks/sample-response-partial-s5gw-down.json` |

用例中的期望值均为**人工手算**后写死的常量（算式写在用例注释里），不是由被测代码再算一遍。

## 已知边界

- 上游默认走 mock 夹具，真实对接需上游工单先落地并提供基址；对接点格式已在上文固定。
- 修改幅度按**词元**（空格分隔）计算，中文按空格分词处理，未接入分词器。
- 驳回原因、拒答与有用的判定依赖上游返回的枚举字段，未在本服务内二次推断。
- 趋势固定按统计月份往前推算月份，不做自然月补数；缺失月份在数据源补齐后自动出现。
