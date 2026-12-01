"""Streamlit UI for Experiment 8.

Run from this directory with ``streamlit run app.py``.  The same workflows can
be executed without Streamlit through ``python run.py`` or the module API.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))
from marketing_os import (  # noqa: E402
    DataValidationError,
    analyze_competitors,
    analyze_consumer_data,
    analyze_experiment_effect,
    calculate_content_opportunities,
    history,
    load_brand_profile,
    load_reviews,
    plan_campaign,
    run_os,
)
from ai_marketing import AIPlanError, generate_local_marketing_plans, generate_marketing_plans, load_ark_config  # noqa: E402

DATA = HERE / "data"
OUTPUT = HERE / "outputs"
DB = HERE / "data" / "marketing_os.sqlite3"


TOPIC_LABELS = {
    "price": "价格",
    "taste": "口味",
    "delivery": "配送",
    "packaging": "包装",
    "service": "服务",
    "freshness": "新鲜度",
}
DIMENSION_LABELS = {
    "consumer_overlap": "消费者重合度",
    "product_overlap": "产品重合度",
    "price_overlap": "价格重合度",
    "brand_popularity": "品牌知名度",
}
VALUE_LABELS = {
    "positive": "正向",
    "mixed": "中性/混合",
    "negative": "负向",
    "priority": "优先测试",
    "test_first": "先做小测",
    "monitor": "持续观察",
    "draft_pending_human_review": "草稿，待人工审核",
    "pending": "待处理",
    "completed": "已完成",
}
KEY_LABELS = {
    "version": "版本",
    "brand_name": "品牌名称",
    "category": "品类",
    "target_audience": "目标受众",
    "brand_voice": "品牌语气",
    "tone": "语气",
    "rules": "规则",
    "prohibited_claims": "禁止宣称",
    "campaign_history": "活动历史",
    "date": "日期",
    "theme": "主题",
    "status": "状态",
    "source": "来源",
    "focal_competitor_brand": "重点竞品品牌",
    "source_file": "来源文件",
    "sample_size": "样本量",
    "rated_count": "有评分数量",
    "missing_rating_count": "缺失评分数量",
    "average_rating": "平均评分",
    "positive_rate_pct": "正向评价比例（%）",
    "problem_rate_pct": "问题评价比例（%）",
    "topic_ranking": "主题排名",
    "rank": "排名",
    "topic": "主题",
    "count": "数量",
    "denominator": "分母",
    "share_pct": "占比（%）",
    "evidence_refs": "证据引用",
    "refs": "证据引用",
    "sentiment": "情绪分布",
    "label": "标签",
    "evidence_boundary": "证据边界",
    "focal_brand": "分析品牌",
    "competitor_count": "竞品数量",
    "ranking": "排名",
    "threat_index": "威胁指数",
    "product_overlap": "产品重合度（%）",
    "price_overlap": "价格重合度（%）",
    "brand_popularity": "品牌知名度（%）",
    "consumer_overlap": "消费者重合度（%）",
    "evidence_ref": "证据引用",
    "top_rival": "主要竞品",
    "threat_index_max": "最高威胁指数",
    "threat_dimensions": "威胁维度",
    "gaps": "差距分析",
    "dimension": "维度",
    "competitor_max_pct": "竞品最高值（%）",
    "gap_to_100_pct": "距离 100% 的差距",
    "formula": "计算公式",
    "opportunities": "机会列表",
    "top_opportunity": "首要机会",
    "demand_count": "需求数量",
    "demand_share_pct": "需求占比（%）",
    "competitor_coverage_pct": "竞品覆盖率（%）",
    "opportunity_score": "机会分数",
    "content_brief": "内容简报",
    "campaign_id": "活动编号",
    "goal": "目标",
    "audience": "受众",
    "channels": "渠道",
    "channel": "渠道",
    "role": "作用",
    "format": "形式",
    "kpis": "关键指标",
    "name": "指标名称",
    "definition": "定义",
    "target": "目标值",
    "risks": "风险",
    "evidence_ledger": "证据台账",
    "claim": "主张",
    "boundary": "边界",
    "human_review": "人工审核",
    "required": "是否需要人工审核",
    "checkpoints": "审核检查点",
    "id": "编号",
    "owner": "负责人",
    "check": "检查内容",
    "experiment_id": "实验编号",
    "groups": "分组结果",
    "group": "组别",
    "control_group": "对照组",
    "treatment_group": "实验组",
    "clicks": "点击数",
    "purchases": "购买数",
    "ctr_pct": "点击率（%）",
    "purchase_rate_pct": "购买率（%）",
    "feedback_count": "反馈数",
    "meaningful_feedback_rate_pct": "有效反馈率（%）",
    "ctr_uplift_pct": "点击率相对提升（%）",
    "purchase_rate_uplift_pct": "购买率相对提升（%）",
    "feedback_topic_ranking": "反馈主题排名",
    "next_optimization": "下一轮优化",
    "limitations": "局限性",
    "run_id": "运行编号",
    "brand": "品牌",
    "ab_ctr_uplift_pct": "A/B 点击率提升（%）",
    "ab_purchase_rate_uplift_pct": "A/B 购买率提升（%）",
    "evidence_count": "证据数量",
    "started_at": "开始时间",
    "completed_at": "完成时间",
    "summary_json": "运行摘要",
}

DOWNLOAD_LABELS = {
    "marketing_os_run.json": "完整运行结果（JSON）",
    "summary.json": "运行摘要（JSON）",
    "analysis_report.md": "分析报告（Markdown）",
    "content_opportunities.csv": "内容机会（CSV）",
    "ab_group_results.csv": "对照实验分组结果（CSV）",
}


def _localize(value, key: str | None = None):
    """Translate result labels for the Chinese classroom interface."""
    if isinstance(value, dict):
        return {_localize_key(k): _localize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_localize(item, key) for item in value]
    if isinstance(value, str):
        if key == "summary_json":
            try:
                return json.dumps(_localize(json.loads(value)), ensure_ascii=False)
            except (TypeError, json.JSONDecodeError):
                return value
        if key == "topic":
            return TOPIC_LABELS.get(value, value)
        if key == "dimension":
            return DIMENSION_LABELS.get(value, value)
        if key in {"status", "label"}:
            return VALUE_LABELS.get(value, value)
        if key == "threat_dimensions":
            return DIMENSION_LABELS.get(value, value)
    return value


def _localize_key(key: str) -> str:
    return KEY_LABELS.get(key, key)


def _server_ark_config() -> dict[str, str | bool]:
    """Read Ark settings from server-side secrets without rendering the key."""
    try:
        return load_ark_config(dict(st.secrets))
    except Exception:
        return load_ark_config()


def _render_ai_plan(plan: dict) -> None:
    labels = {
        "insight": "数据洞察",
        "strategy": "策略",
        "core_message": "核心文案方向",
        "audience": "目标人群",
        "channels": "渠道",
        "content_formats": "内容形式",
        "ab_test": "A/B 测试",
        "kpis": "关键指标",
        "evidence_basis": "证据依据",
        "risks": "风险",
        "human_review": "人工审核",
    }
    for key, label in labels.items():
        value = plan.get(key)
        if value in (None, "", []):
            continue
        st.markdown(f"**{label}**")
        if isinstance(value, (dict, list)):
            st.json(value)
        else:
            st.write(value)


def _table(rows: list[dict]) -> None:
    if rows:
        st.dataframe(_localize(rows), use_container_width=True, hide_index=True)
    else:
        st.info("暂无数据")


def main() -> None:
    st.set_page_config(page_title="人工智能营销操作系统", page_icon="📈", layout="wide")
    st.title("人工智能营销操作系统")
    st.caption("实验八 · 数据 → 洞察 → 决策 → 内容 → 测试 → 优化（v1.0）")
    with st.sidebar:
        st.header("运行配置")
        brand_file = st.file_uploader("上传品牌档案 JSON", type=["json"])
        review_file = st.file_uploader("上传消费者数据 CSV", type=["csv"])
        competitor_file = st.file_uploader("上传竞品数据 CSV", type=["csv"])
        experiment_file = st.file_uploader("上传匿名对照实验/问卷数据 CSV", type=["csv"])
        run_button = st.button("运行整套营销分析", type="primary", use_container_width=True)
        st.divider()
        st.caption("默认使用 data 文件夹中的可复现实验样本。")

    paths = {
        "brand": DATA / "brand_profile.json",
        "reviews": DATA / "consumer_reviews.csv",
        "competitors": DATA / "competitors.csv",
        "experiment": DATA / "ab_test_anonymous.csv",
    }
    if run_button:
        # Uploaded files are staged in memory only for the current run; this
        # keeps the included sample files untouched and preserves provenance.
        if any((brand_file, review_file, competitor_file, experiment_file)) and not all((brand_file, review_file, competitor_file, experiment_file)):
            st.error("上传模式需要同时提供品牌、消费者、竞品和对照实验四个文件。")
            return
        try:
            with tempfile.TemporaryDirectory(prefix="marketing-os-") as temp:
                staged = {}
                uploads = {"brand": brand_file, "reviews": review_file, "competitors": competitor_file, "experiment": experiment_file}
                for key, uploaded in uploads.items():
                    if uploaded is not None:
                        target = Path(temp) / uploaded.name
                        target.write_bytes(uploaded.getvalue())
                        staged[key] = target
                chosen = staged or paths
                result = run_os(chosen["brand"], chosen["reviews"], chosen["competitors"], chosen["experiment"], OUTPUT, DB)
            st.session_state["result"] = result
            st.success(f"运行完成，编号：{result['run_id']}")
        except (DataValidationError, OSError, ValueError) as exc:
            st.error(f"运行失败：{exc}")

    result = st.session_state.get("result")
    if result is None and (OUTPUT / "marketing_os_run.json").exists():
        result = json.loads((OUTPUT / "marketing_os_run.json").read_text(encoding="utf-8"))
    if result is None:
        st.info("点击左侧按钮开始运行，或先查看默认样本的历史结果。")
        _table(history(DB, 10))
        return

    summary = result["summary"]
    top_pain_point = TOPIC_LABELS.get(summary["top_pain_point"], summary["top_pain_point"])
    top_opportunity = TOPIC_LABELS.get(summary["top_opportunity"], summary["top_opportunity"])
    cols = st.columns(5)
    for col, label, value in zip(cols, ["消费者样本", "平均评分", "首要痛点", "内容机会", "购买率提升"], [summary["sample_size"], result["consumer"]["average_rating"], top_pain_point, top_opportunity, f"{summary['ab_purchase_rate_uplift_pct']}%"]):
        col.metric(label, value)

    competitor_result = result["competitors"]
    competitor_cols = st.columns(3)
    competitor_cols[0].metric("主要竞品", competitor_result.get("top_rival") or "暂无")
    competitor_cols[1].metric("竞品数量", competitor_result.get("competitor_count", 0))
    competitor_cols[2].metric("最高威胁指数", competitor_result.get("threat_index_max", 0))
    st.caption("竞品情报摘要：点击下方“竞品情报”标签查看完整排名和差距分析。")

    tabs = st.tabs(["品牌档案", "消费者洞察", "竞品情报", "内容机会", "营销方案", "效果分析", "证据与下载", "历史记录"])
    with tabs[0]:
        st.json(_localize(result["brand"]))
    with tabs[1]:
        _table(result["consumer"]["topic_ranking"])
        st.caption(result["consumer"]["evidence_boundary"])
    with tabs[2]:
        st.subheader("竞品排名")
        _table(result["competitors"]["ranking"])
        st.subheader("竞品差距分析")
        _table(result["competitors"]["gaps"])
        st.caption(result["competitors"]["evidence_boundary"])
    with tabs[3]:
        _table(result["content_opportunities"]["opportunities"])
        st.caption(result["content_opportunities"]["formula"])
    with tabs[4]:
        campaign = result["campaign"]
        top = result["content_opportunities"].get("top_opportunity") or {}
        st.subheader("一页营销方案")
        st.caption(f"方案编号：{campaign['campaign_id']} · 状态：{_localize(campaign['status'], 'status')}")
        plan_cols = st.columns(3)
        plan_cols[0].metric("营销问题", f"{top_pain_point}反馈较集中")
        plan_cols[1].metric("优先主题", TOPIC_LABELS.get(str(top.get('topic', '待验证需求')), str(top.get('topic', '待验证需求'))))
        plan_cols[2].metric("主要竞品", competitor_result.get("top_rival") or "暂无")

        st.markdown("#### 1. 营销目标")
        st.write(campaign["goal"])
        st.markdown("#### 2. 核心策略")
        st.write(f"围绕“{campaign['theme']}”制作可核验的内容，把用户最关心的{TOPIC_LABELS.get(str(top.get('topic', '需求')), str(top.get('topic', '需求')))}讲清楚，再用小流量 A/B 测试验证点击、购买和反馈。")
        st.markdown("#### 3. 目标人群")
        st.write("、".join(str(item) for item in campaign.get("audience", [])))
        st.markdown("#### 4. 广告内容方向")
        st.info(top.get("content_brief", "先提出可验证的内容假设，再邀请用户参加小样本测试。"))
        st.markdown("#### 5. 执行渠道")
        _table(campaign["channels"])
        st.markdown("#### 6. A/B 测试与考核指标")
        st.write("A 组使用原始广告作为对照；B 组只改变核心利益点表达，其他曝光条件、渠道和落地页保持一致。")
        _table(campaign["kpis"])
        st.markdown("#### 7. 发布前检查")
        _table(campaign["human_review"]["checkpoints"])
        st.markdown("#### 8. 当前结果带来的下一步")
        st.write(result["experiment_effect"]["next_optimization"])
        st.caption("；".join(campaign.get("risks", [])))
        st.markdown("#### 9. 本地多方案草案（无需 API）")
        st.caption("方案根据本次运行的聚合数据直接生成，不调用外部服务，也不需要 API 密钥。")
        plan_count = st.slider("生成方案数量", min_value=2, max_value=5, value=3, key="local_plan_count")
        if st.button("生成多套营销方案", type="secondary", key="generate_local_plans"):
            st.session_state["local_plans"] = generate_local_marketing_plans(result, plan_count)
            st.session_state["local_plans_run_id"] = result.get("run_id")
            st.success("已生成本地营销方案，可直接展开查看。")
        current_plans = st.session_state.get("local_plans", []) if st.session_state.get("local_plans_run_id") == result.get("run_id") else []
        for index, plan in enumerate(current_plans, start=1):
            title = str(plan.get("name") or f"本地方案 {index}")
            with st.expander(f"方案 {index}：{title}", expanded=index == 1):
                _render_ai_plan(plan)
        if current_plans:
            st.warning("方案为规则生成草案，发布前请人工核对事实、价格、优惠、素材和合规要求。")
        st.markdown("#### 10. 火山方舟 AI 方案（可选）")
        ark_config = _server_ark_config()
        if not ark_config["configured"]:
            st.info("当前未配置火山方舟。无需配置即可使用上方本地生成；如需启用，请在 Streamlit Secrets 中设置 ARK_API_KEY、ARK_MODEL，可选设置 ARK_BASE_URL。")
        else:
            ark_calls = int(st.session_state.get("ark_plan_calls", 0))
            if ark_calls < 1:
                ark_count = st.slider("方舟生成数量", min_value=2, max_value=5, value=3, key="ark_plan_count")
                if st.button("使用火山方舟生成", type="secondary", key="generate_ark_plans"):
                    st.session_state["ark_plan_calls"] = ark_calls + 1
                    with st.spinner("正在通过火山方舟生成方案草案…"):
                        try:
                            st.session_state["ark_plans"] = generate_marketing_plans(result, ark_config, ark_count)
                            st.session_state["ark_plans_run_id"] = result.get("run_id")
                        except AIPlanError as exc:
                            st.error(f"方舟方案生成失败：{exc}")
            else:
                st.caption("本次会话已发起一次方舟请求；如需再次生成，可刷新页面。")
            current_ark_plans = st.session_state.get("ark_plans", []) if st.session_state.get("ark_plans_run_id") == result.get("run_id") else []
            for index, plan in enumerate(current_ark_plans, start=1):
                title = str(plan.get("name") or f"方舟方案 {index}")
                with st.expander(f"方舟方案 {index}：{title}", expanded=index == 1):
                    _render_ai_plan(plan)
            if current_ark_plans:
                st.warning("方舟输出是待审核草案，发布前请核对事实、价格、优惠、素材和合规要求。")
    with tabs[5]:
        _table(result["experiment_effect"]["groups"])
        st.metric("点击率相对提升", f"{result['experiment_effect']['ctr_uplift_pct']}%")
        st.metric("购买率相对提升", f"{result['experiment_effect']['purchase_rate_uplift_pct']}%")
        st.info(result["experiment_effect"]["next_optimization"])
        st.caption("；".join(result["experiment_effect"]["limitations"]))
    with tabs[6]:
        st.json(_localize(result["evidence_ledger"]))
        for file in ("marketing_os_run.json", "summary.json", "analysis_report.md", "content_opportunities.csv", "ab_group_results.csv"):
            path = OUTPUT / file
            if path.exists():
                st.download_button(f"下载{DOWNLOAD_LABELS.get(file, file)}", path.read_bytes(), file_name=file, key=file)
    with tabs[7]:
        _table(history(DB, 20))


if __name__ == "__main__":
    main()
