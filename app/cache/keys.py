from __future__ import annotations

KEY_PREFIX = "dash:ai-adoption"


def build_cache_key(caliber_version: str, site_id: str, period: str) -> str:
    """缓存键规则：dash:ai-adoption:<口径库版本>:<站点>:<统计月份>。

    口径库版本参与键，口径或阈值变更后旧键自然失效，不会命中过期结果。
    """
    return KEY_PREFIX + ":" + caliber_version + ":" + site_id + ":" + period
