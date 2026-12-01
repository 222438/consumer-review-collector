"""Server-side generation of marketing-plan drafts through an OpenAI-compatible API.

The API key is read from Streamlit secrets or environment variables. It is never
included in the page state, prompt, logs, or repository. Only aggregate analysis
results are sent to the model; raw review text is deliberately excluded.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIPlanError(RuntimeError):
    """Raised when a server-side plan-generation request cannot be completed."""


def load_ai_config(secrets: Mapping[str, object] | None = None) -> dict[str, str | bool]:
    """Load server-side settings without exposing the secret value."""
    values = secrets or {}
    api_key = str(values.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    base_url = str(values.get("OPENAI_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip().rstrip("/")
    model = str(values.get("OPENAI_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()
    return {"configured": bool(api_key), "api_key": api_key, "base_url": base_url, "model": model}


def build_plan_prompt(result: Mapping[str, object], count: int = 3) -> tuple[str, str]:
    """Build a compact prompt from aggregate evidence, excluding raw reviews."""
    summary = result.get("summary", {})
    consumer = result.get("consumer", {})
    competitors = result.get("competitors", {})
    content = result.get("content_opportunities", {})
    effect = result.get("experiment_effect", {})
    brand = result.get("brand", {})
    campaign = result.get("campaign", {})
    evidence = {
        "brand": {
            "name": brand.get("brand_name"),
            "category": brand.get("category"),
            "target_audience": brand.get("target_audience"),
            "brand_voice": brand.get("brand_voice"),
        },
        "consumer_aggregates": {
            "sample_size": consumer.get("sample_size"),
            "average_rating": consumer.get("average_rating"),
            "positive_rate_pct": consumer.get("positive_rate_pct"),
            "problem_rate_pct": consumer.get("problem_rate_pct"),
            "topic_ranking": consumer.get("topic_ranking", [])[:6] if isinstance(consumer.get("topic_ranking"), list) else [],
        },
        "competitor_snapshot": {
            "top_rival": competitors.get("top_rival"),
            "threat_index_max": competitors.get("threat_index_max"),
            "ranking": competitors.get("ranking", [])[:4] if isinstance(competitors.get("ranking"), list) else [],
        },
        "content_opportunity": content.get("top_opportunity"),
        "ab_result": {
            "groups": effect.get("groups", []),
            "ctr_uplift_pct": effect.get("ctr_uplift_pct"),
            "purchase_rate_uplift_pct": effect.get("purchase_rate_uplift_pct"),
            "next_optimization": effect.get("next_optimization"),
        },
        "current_rule_based_plan": {
            "theme": campaign.get("theme"),
            "goal": campaign.get("goal"),
            "risks": campaign.get("risks", []),
        },
        "summary": summary,
    }
    system = (
        "你是营销策略分析助手。只根据提供的聚合数据生成营销方案草案，不能编造市场份额、"
        "用户原话或未提供的事实。每套方案必须写明证据依据、假设、测试指标和风险。"
        "输出必须是 JSON 对象，格式为 {\"plans\": [ ... ]}。"
    )
    user = (
        f"请为这个品牌生成 {max(1, min(int(count), 5))} 套彼此不同的营销方案。"
        "每套方案包含 name、insight、strategy、core_message、audience、channels、"
        "content_formats、ab_test、kpis、evidence_basis、risks、human_review。"
        "channels、content_formats、kpis、evidence_basis、risks、human_review 都必须是数组；"
        "ab_test 必须包含 control、treatment、primary_metric、guardrail_metric。"
        "方案定位为小流量验证草案，禁止使用‘全网第一’‘行业领先’等绝对化宣传。\n\n"
        + json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))
    )
    return system, user


def _extract_json(text: str) -> object:
    cleaned = text.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        cleaned = fenced.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise AIPlanError("模型返回的营销方案不是有效 JSON") from exc


def _response_text(payload: Mapping[str, object]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise AIPlanError("模型返回中没有 choices")
    first = choices[0]
    if not isinstance(first, Mapping):
        raise AIPlanError("模型返回格式不正确")
    message = first.get("message")
    if not isinstance(message, Mapping):
        raise AIPlanError("模型返回中没有 message")
    content = message.get("content")
    if isinstance(content, str):
        return content
    raise AIPlanError("模型返回中没有文本内容")


def generate_marketing_plans(result: Mapping[str, object], config: Mapping[str, object], count: int = 3, timeout: int = 35) -> list[dict[str, object]]:
    """Call the server-side chat-completions endpoint and validate plan shape."""
    api_key = str(config.get("api_key") or "").strip()
    if not api_key:
        raise AIPlanError("未配置后端 AI 密钥")
    base_url = str(config.get("base_url") or "https://api.openai.com/v1").rstrip("/")
    model = str(config.get("model") or "gpt-4o-mini")
    system, user = build_plan_prompt(result, count)
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.8,
        "response_format": {"type": "json_object"},
    }
    request = Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Do not include response bodies: some providers echo request metadata.
        raise AIPlanError(f"AI 服务请求失败（HTTP {exc.code}）") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise AIPlanError("AI 服务暂时无法连接") from exc
    if not isinstance(payload, Mapping):
        raise AIPlanError("AI 服务返回格式不正确")
    parsed = _extract_json(_response_text(payload))
    plans = parsed.get("plans") if isinstance(parsed, Mapping) else None
    if not isinstance(plans, list) or not plans:
        raise AIPlanError("AI 服务没有返回方案列表")
    clean: list[dict[str, object]] = []
    for item in plans[: max(1, min(int(count), 5))]:
        if isinstance(item, Mapping):
            clean.append(dict(item))
    if not clean:
        raise AIPlanError("AI 服务返回的方案为空")
    return clean


__all__ = ["AIPlanError", "load_ai_config", "build_plan_prompt", "generate_marketing_plans"]
