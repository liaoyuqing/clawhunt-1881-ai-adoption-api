# AI 采纳率面板聚合接口 · OpenAPI 片段

完整文档见 `docs/openapi/ai-adoption-openapi.json`（由 `python scripts/export_openapi.py` 从应用直接导出）。

## 路径

- `GET /api/dash/ai-adoption` — AI 采纳率面板聚合数据
- `GET /api/dash/ai-adoption/caliber` — 口径库指标注册表
- `GET /healthz` — 存活探针

## GET /api/dash/ai-adoption

### 查询参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- | --- |
| `site_id` | query | string | 是 | 站点标识；调用方须有该站点读权限 |
| `period` | query | string | 是 | 统计月份，格式 `YYYY-MM` |

### 响应字段（data 部分）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `site_id` | string | 站点标识 |
| `period` | string | 统计月份 |
| `caliber_version` | string | 口径库版本，参与缓存键 |
| `caliber_codes` | string[] | 本次用到的口径库指标编码 |
| `thresholds.low_adoption_rate` | number | 低采纳阈值（取自口径库配置） |
| `thresholds.low_adoption_consecutive_months` | int | 连续低月数要求 |
| `data_status` | string | `complete` / `partial`，整体数据完整度 |
| `missing_sources` | object[] | 缺失来源标识：来源编码、原因、受影响功能 |
| `features` | object[] | 按 AI 功能的指标集合 |
| `features[].feature_code` | string | 功能编码 |
| `features[].feature_name` | string | 功能名称 |
| `features[].metrics` | object | 按口径库编码给出的指标值 |
| `features[].flag` | string/null | `low_adoption` 或空 |
| `features[].flags` | string[] | 标记数组 |
| `features[].low_adoption_detail` | object | 阈值、连续月数、低于阈值的月份列表 |
| `features[].data_status` | string | 该功能的数据完整度 |
| `features[].missing_sources` | string[] | 该功能缺失的来源编码 |
| `trend` | object[] | 近 6 个月趋势，每月各功能的核心指标 |
| `trend_months` | int | 趋势覆盖月数 |
| `cache` | string | `miss` / `hit`，本次是否命中缓存 |

### 指标编码

| 编码 | 含义 | 单位 | 适用范围 |
| --- | --- | --- | --- |
| `AI_OUTPUT_COUNT` | 输出数 | 条 | 全部功能 |
| `AI_ADOPTED_COUNT` | 采纳数 | 条 | 全部功能 |
| `AI_ADOPTION_RATE` | 采纳率 | 比率 | 全部功能 |
| `AI_EDIT_RATIO_MEDIAN` | 修改幅度中位数 | 比率 | 全部功能 |
| `AI_REJECTED_COUNT` | 驳回数 | 条 | 全部功能 |
| `AI_REJECTION_REASON_DIST` | 驳回原因分布 | 条 | 全部功能 |
| `AI_REFUSAL_RATE` | 拒答率 | 比率 | 知识问答 |
| `AI_USEFUL_RATE` | 有用率 | 比率 | 知识问答 |
| `AI_ESCALATION_RATE` | 升级人工率 | 比率 | 智能客服 |

### 统一响应信封

```json
{
  "code": 0,
  "message": "ok",
  "data": { "...": "见上表" },
  "request_id": "req-..."
}
```

错误响应同结构：`code` 非 0，`data` 为 `null`。错误码：

| 错误码 | HTTP | 含义 |
| --- | --- | --- |
| `40001` | 400 | 统计月份格式非法 |
| `40100` | 401 | 缺少或无法识别请求主体 |
| `40300` | 403 | 无权访问该站点 |

## 权限依赖

请求需带主体标识头 `X-Actor-Id`（头名可用环境变量 `ACTOR_HEADER` 覆盖）。
主体须对 `site_id` 有读权限，否则返回 `40300`。

## 缓存

- 缓存键：`dash:ai-adoption:<口径库版本>:<site_id>:<period>`
- TTL：默认 60 秒，由环境变量 `DASH_AI_ADOPTION_CACHE_TTL_SECONDS` 控制
- 后端：`CACHE_BACKEND=memory`（默认）或 `redis`（需设置 `REDIS_URL`）
- 降级结果不写入缓存，避免上游恢复后仍返回残缺数据
