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


def generate_local_marketing_plans(result: Mapping[str, object], count: int = 3) -> list[dict[str, object]]:
    """Generate evidence-linked plan drafts locally, without an API or network call.

    This is intentionally deterministic: the same aggregate analysis produces the
    same plans, making the classroom demo reproducible and easy to audit.
    """
    brand = result.get("brand", {})
    consumer = result.get("consumer", {})
    competitors = result.get("competitors", {})
    content = result.get("content_opportunities", {})
    effect = result.get("experiment_effect", {})
    summary = result.get("summary", {})
    brand_name = str(brand.get("brand_name") or "本品牌")
    audience = list(brand.get("target_audience") or ["核心消费者"])
    topic_rows = consumer.get("topic_ranking", [])
    top = content.get("top_opportunity") or (topic_rows[0] if topic_rows else {})
    topic = str(top.get("topic") or "核心需求")
    topic_label = {"price": "价格价值", "taste": "口味体验", "delivery": "配送效率", "packaging": "包装体验", "service": "服务体验", "freshness": "新鲜度"}.get(topic, topic)
    rival = str(competitors.get("top_rival") or "主要竞品")
    evidence = list(top.get("evidence_refs") or consumer.get("evidence_refs") or [])
    next_optimization = str(effect.get("next_optimization") or "继续观察点击、购买和有效反馈")
    variants = [
        ("痛点证据型", f"用真实反馈解释{topic_label}，让用户在购买前看懂选择理由。", f"{topic_label}看得见，选择更放心", ["短视频实测", "评论卡片", "门店二维码"], "把抽象卖点改成可验证的前后对比"),
        ("价值转化型", f"围绕{topic_label}设计清晰的价值组合，先验证信息是否提升购买意愿。", f"一次说清{topic_label}，现在就能试", ["信息流广告", "优惠落地页", "社群投票"], "同一优惠条件下比较利益点表达"),
        ("体验种草型", f"用场景化内容展示{topic_label}，降低首次尝试的决策成本。", f"{topic_label}，从第一口/第一次体验开始", ["达人体验帖", "短视频", "用户打卡"], "比较功能说明与真实体验叙事"),
        ("竞品差异型", f"针对{rival}的可见优势，突出本品牌在{topic_label}上的证据差异。", f"不只比价格，{topic_label}也要有证据", ["对比长图", "搜索广告", "门店物料"], "控制价格信息不变，只更换差异化证据"),
        ("互动共创型", f"邀请目标用户参与{topic_label}选择，把反馈直接用于下一轮内容优化。", f"你来选，我们把{topic_label}做得更好", ["问卷", "社群", "UGC话题"], "比较单向介绍与互动提问的有效反馈率"),
    ]
    plans: list[dict[str, object]] = []
    for name, insight, message, channels, test_idea in variants[: max(1, min(int(count), 5))]:
        plans.append({
            "name": f"{brand_name}{name}方案",
            "insight": insight,
            "strategy": f"以{topic_label}为主线，先做小流量验证，再根据数据迭代。",
            "core_message": message,
            "audience": audience,
            "channels": channels,
            "content_formats": ["15–30秒短视频", "一页图文", "行动按钮"],
            "ab_test": {"control": "原有卖点表达", "treatment": test_idea, "primary_metric": "点击率与购买率", "guardrail_metric": "有效反馈率与投诉率"},
            "kpis": ["点击率相对提升 ≥10%（以 A 组为基线）", "购买率不低于 A 组", "记录有效反馈及样本量"],
            "evidence_basis": [f"内容机会：{topic_label}", f"消费者样本：{summary.get('sample_size', consumer.get('sample_size', 0))} 条", f"证据引用：{len(evidence)} 条", f"上一轮建议：{next_optimization}"],
            "risks": ["课堂样本不能代表全部市场", "价格、优惠和功效表述需发布前人工核验", "竞品指标是结构化快照，不等于市场份额"],
            "human_review": ["核对文案中的事实、价格和优惠", "确认 A/B 分组和曝光条件一致", "确认素材与品牌禁用词规则一致"],
        })
    return plans


def load_ai_config(secrets: Mapping[str, object] | None = None) -> dict[str, str | bool]:
    """Load server-side settings without exposing the secret value."""
    values = secrets or {}
    api_key = str(values.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    base_url = str(values.get("OPENAI_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip().rstrip("/")
    model = str(values.get("OPENAI_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip()
    return {"configured": bool(api_key), "api_key": api_key, "base_url": base_url, "model": model}


def load_ark_config(secrets: Mapping[str, object] | None = None) -> dict[str, str | bool]:
    """Load Volcengine Ark settings for its OpenAI-compatible chat endpoint."""
    values = secrets or {}
    api_key = str(values.get("ARK_API_KEY") or os.getenv("ARK_API_KEY") or "").strip()
    base_url = str(
        values.get("ARK_BASE_URL")
        or os.getenv("ARK_BASE_URL")
        or "https://ark.cn-beijing.volces.com/api/v3"
    ).strip().rstrip("/")
    model = str(values.get("ARK_MODEL") or os.getenv("ARK_MODEL") or "").strip()
    return {"configured": bool(api_key and model), "api_key": api_key, "base_url": base_url, "model": model}


def build_plan_prompt(result: Mapping[str, object], count: int = 3) -> tuple[str, str]:
    """Build a compact prompt from aggregate evidence, excluding raw reviews."""
    summary = result.get("summary", {})
    consumer = result.get("consumer", {})
    competitors = result.get("competitors", {})
    content = result.get("content_opportunities", {})
    effect = result.get("experiment_effect", {})
    brand = result.get("brand", {})
    campaign = result.get("campaign", {})
    topic_fields = ("rank", "topic", "count", "denominator", "share_pct")
    competitor_fields = ("brand", "rank", "threat_index", "consumer_overlap", "product_overlap", "price_overlap", "brand_popularity")
    opportunity = content.get("top_opportunity") or {}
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
            "topic_ranking": [
                {key: row.get(key) for key in topic_fields}
                for row in consumer.get("topic_ranking", [])[:6]
                if isinstance(row, Mapping)
            ] if isinstance(consumer.get("topic_ranking"), list) else [],
        },
        "competitor_snapshot": {
            "top_rival": competitors.get("top_rival"),
            "threat_index_max": competitors.get("threat_index_max"),
            "ranking": [
                {key: row.get(key) for key in competitor_fields}
                for row in competitors.get("ranking", [])[:4]
                if isinstance(row, Mapping)
            ] if isinstance(competitors.get("ranking"), list) else [],
        },
        "content_opportunity": {key: opportunity.get(key) for key in ("topic", "status", "opportunity_score", "demand_share_pct", "content_brief")},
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
        "summary": {key: summary.get(key) for key in ("sample_size", "top_pain_point", "top_opportunity", "top_rival", "ab_ctr_uplift_pct", "ab_purchase_rate_uplift_pct")},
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
        "temperature": 0.7,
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
        if exc.code in {401, 403}:
            raise AIPlanError("AI 服务鉴权失败（HTTP 401/403）：请检查密钥是否有效、是否已撤销，以及 OPENAI_BASE_URL 是否对应同一服务商") from exc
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


__all__ = ["AIPlanError", "load_ai_config", "load_ark_config", "build_plan_prompt", "generate_marketing_plans", "generate_local_marketing_plans"]
