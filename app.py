import streamlit as st
import akshare as ak
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import json
import os
import base64
import requests

st.set_page_config(layout="wide", page_title="财富硬来")

RED, GREEN = "#b22222", "#2e8b57"
PIE_COLORS = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F",
    "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC",
    "#86BCB6", "#F1CE63", "#D37295", "#A0CBE8", "#FFBE7D"
]

# ========== GitHub 持久化配置 ==========
GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
GITHUB_REPO = st.secrets.get("GITHUB_REPO", "")
GITHUB_BRANCH = st.secrets.get("GITHUB_BRANCH", "main")
INPUT_FILE = st.secrets.get("INPUT_FILE", "portfolio_inputs.json")

st.markdown("""
<style>
@media (max-width: 768px) {
    [data-testid="stDataFrame"] { overflow-x: auto !important; }
    [data-testid="stDataFrame"] > div { min-width: 800px; }
    [data-testid="stPlotlyChart"] { width: 100% !important; }
    html, body, .stMarkdown, .stText, .stCaption, label, input, textarea, select, button { font-size: 12px !important; }
    h1, h2, h3 { font-size: 14px !important; line-height: 1.3 !important; }
}
</style>
""", unsafe_allow_html=True)

page = st.sidebar.radio("页面", ["财富持仓分析", "自选财富看板", "指数监控"], index=0)

FUNDS_PORTFOLIO = {
    "025500": ("东方阿尔法科技智选混合C", "存储"),
    "017811": ("东方人工智能主题混合C", "半设"),
    "024418": ("华夏上证科创板半导体材料", "半设"),
    "021528": ("财通成长优选混合C", "创业"),
    "018483": ("鹏华创业板50ETF联接C", "创业"),
    "024701": ("嘉实中证港股通创新药ETF联接C", "创新药"),
    "018384": ("招商上证综合指数增强C", "上证综指"),
    "018816": ("方正富邦核心优势混合C", "存储"),
    "022502": ("国泰黄金ETF联接E", "黄金"),
    "000218": ("国泰黄金ETF联接A", "黄金"),
    "002207": ("前海开源金银珠宝混合C", "黄金"),
    "012603": ("富安达富利纯债C", "纯债"),
    "006432": ("汇安鼎利纯债C", "纯债"),
    "003227": ("中信保诚稳健债券C", "纯债"),
    "006185": ("格林泓鑫纯债C", "纯债"),
}

FUNDS_BOARD = {
    "025500": ("东方阿尔法科技智选混合C", "存储", "科技"),
    "017811": ("东方人工智能主题混合C", "半设", "科技"),
    "021528": ("财通成长优选混合C", "创业", "科技"),
    "018483": ("鹏华创业板50ETF联接C", "创业", "科技"),
    "024701": ("嘉实中证港股通创新药ETF联接C", "创新药", "防御药"),
    "018384": ("招商上证综合指数增强C", "上证综指", "大盘指数"),
    "018816": ("方正富邦核心优势混合C", "存储", "科技"),
    "022502": ("国泰黄金ETF联接E", "黄金", "金属"),
    "000218": ("国泰黄金ETF联接A", "黄金", "金属"),
    "002207": ("前海开源金银珠宝混合C", "黄金", "金属"),
    "012603": ("富安达富利纯债C", "纯债", "纯债"),
    "006432": ("汇安鼎利纯债C", "纯债", "纯债"),
    "003227": ("中信保诚稳健债券C", "纯债", "纯债"),
    "006185": ("格林泓鑫纯债C", "纯债", "纯债"),
    "024418": ("华夏上证科创板半导体材料", "半设", "科技"),
    "024975": ("华泰柏瑞上证科创板半导体", "半设", "科技"),
    "025687": ("国泰半导体制造精选混合发", "半设", "科技"),
    "020640": ("广发半导体设备ETF联接", "半设", "科技"),
    "011036": ("嘉实稀土", "稀土", "金属"),
    "025857": ("华夏中证电网设备", "电网设备", "能源"),
    "026266": ("广发储能电池", "储能", "能源"),
}

HOLDINGS = {
    "025500": (54274.23, 1.6303), "017811": (47565.21, 3.4344),
    "021528": (4223.82, 3.7595), "018483": (2858.09, 1.5135),
    "024701": (47419.52, 0.8424), "018384": (1986.03, 1.2570),
    "018816": (9931.58, 1.8793), "022502": (6860.86, 3.5459),
    "000218": (7400.00, 3.4130), "002207": (1134.75, 3.1874),
    "012603": (0.0, 1.0), "006432": (0.0, 1.0),
    "003227": (0.0, 1.0), "006185": (0.0, 1.0),
}

DAY_CHANGES = ["前一日", "前两日", "前三日", "前四日", "前五日"]
PERIODS = ["近1周", "近1月", "近3月", "近6月", "近1年"]

@st.cache_data(ttl=3600)
def get_fund_nav(code):
    try:
        df = ak.fund_open_fund_info_em(symbol=code, indicator="单位净值走势")
    except Exception:
        return pd.DataFrame()
    if df is None or df.empty:
        return pd.DataFrame()
    cols = list(df.columns)
    date_col = "净值日期" if "净值日期" in cols else cols[0]
    nav_col = "单位净值" if "单位净值" in cols else cols[1]
    rate_col = "日增长率" if "日增长率" in cols else None
    out = pd.DataFrame({
        "date": pd.to_datetime(df[date_col]),
        "nav": pd.to_numeric(df[nav_col], errors="coerce"),
        "daily_rate": pd.to_numeric(df[rate_col], errors="coerce") if rate_col else np.nan,
    }).dropna(subset=["date", "nav"]).sort_values("date").reset_index(drop=True)
    if out["daily_rate"].isna().all():
        out["daily_rate"] = out["nav"].pct_change() * 100
    return out

@st.cache_data(ttl=3600)
def get_fund_rank():
    try:
        df = ak.fund_open_fund_rank_em(symbol="全部")
        return df if df is not None and not df.empty else pd.DataFrame()
    except Exception:
        return pd.DataFrame()

def calc_recent_daily(df, k):
    return float(df["daily_rate"].iloc[-k]) if len(df) >= k and not pd.isna(df["daily_rate"].iloc[-k]) else np.nan

def calc_from_low(latest_nav, low_nav):
    return (latest_nav - low_nav) / low_nav * 100 if low_nav and not pd.isna(low_nav) else np.nan

def ref_color(val, cap=10.0):
    if val is None or pd.isna(val):
        return ""
    v = max(min(float(val), cap), -cap)
    i = abs(v) / cap
    if v >= 0:
        rgb = (int(255 + (214 - 255) * i), int(255 + (79 - 255) * i), int(255 + (79 - 255) * i))
    else:
        rgb = (int(255 + (80 - 255) * i), int(255 + (170 - 255) * i), int(255 + (120 - 255) * i))
    tc = "#ffffff" if i > 0.62 else "#222222"
    return f"background-color: rgb({rgb[0]},{rgb[1]},{rgb[2]}); color: {tc}; font-weight: 500;"

def font_color_only(val):
    if val is None or pd.isna(val):
        return ""
    return f"color: {RED}; font-weight: 600;" if val > 0 else (f"color: {GREEN}; font-weight: 600;" if val < 0 else "color: #666666; font-weight: 500;")

def ratio_bar(val, cap=50.0):
    if val is None or pd.isna(val):
        return ""
    pct = max(min(float(val), cap), 0.0) / cap * 100
    return f"background: linear-gradient(90deg, rgba(178,34,34,0.35) {pct:.1f}%, transparent {pct:.1f}%); font-weight: 600;"

# ========== GitHub 持久化 ==========
def _github_headers():
    return {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

def load_state():
    """从 GitHub 仓库读取 portfolio_inputs.json"""
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return {}
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{INPUT_FILE}"
    try:
        r = requests.get(url, headers=_github_headers(), params={"ref": GITHUB_BRANCH}, timeout=10)
        if r.status_code == 200:
            data = r.json()
            content = base64.b64decode(data["content"]).decode("utf-8")
            return json.loads(content)
    except Exception:
        pass
    return {}

def save_state(data):
    """把 portfolio_inputs.json 提交回 GitHub 仓库"""
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{INPUT_FILE}"
    content_str = json.dumps(data, ensure_ascii=False, indent=2)
    content_b64 = base64.b64encode(content_str.encode("utf-8")).decode("utf-8")

    sha = None
    try:
        r = requests.get(url, headers=_github_headers(), params={"ref": GITHUB_BRANCH}, timeout=10)
        if r.status_code == 200:
            sha = r.json().get("sha")
    except Exception:
        pass

    payload = {
        "message": "更新持仓输入数据",
        "content": content_b64,
        "branch": GITHUB_BRANCH,
    }
    if sha:
        payload["sha"] = sha

    try:
        requests.put(url, headers=_github_headers(), json=payload, timeout=10)
    except Exception:
        pass

def build_fund_style(df_raw, fund_col="基金", sector_col="所属板块", type_col=None, hold_cols=True):
    styles = pd.DataFrame("", index=df_raw.index, columns=df_raw.columns)
    for i in df_raw.index:
        if fund_col in df_raw.columns:
            styles.at[i, fund_col] = "font-size: 12px; font-weight: normal;"
        if sector_col in df_raw.columns:
            styles.at[i, sector_col] = "color:#444; font-weight:500;"
        if type_col and type_col in df_raw.columns:
            styles.at[i, type_col] = "color:#444; font-weight:500;"
    if hold_cols and "基金" in df_raw.columns:
        total_mask = df_raw["基金"] == "总计"
        for i in df_raw.index[total_mask]:
            for c in df_raw.columns:
                styles.at[i, c] += "font-weight: 700; background-color:#f5f5f5;"
    for col in ["持有收益"]:
        if col in df_raw.columns:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if not pd.isna(raw):
                    styles.at[i, col] = font_color_only(raw)
    for col in ["持有收益率", "低点涨幅"]:
        if col in df_raw.columns:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if pd.isna(raw):
                    continue
                styles.at[i, col] = ref_color(raw, 60.0) + "text-align: center;"
    for col in DAY_CHANGES:
        if col in df_raw.columns:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if not pd.isna(raw):
                    styles.at[i, col] = font_color_only(raw)
    for col in PERIODS:
        if col in df_raw.columns:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if pd.isna(raw):
                    continue
                cap = 10.0 if col in ["近1周", "近1月"] else (25.0 if col in ["近3月", "近6月"] else 60.0)
                styles.at[i, col] = ref_color(raw, cap)
    for col in ["买入占比", "持仓占比"]:
        if col in df_raw.columns:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if not pd.isna(raw):
                    styles.at[i, col] = ratio_bar(raw)
    return styles

def fill_rank(row, rank_df, code):
    if not rank_df.empty and "基金代码" in rank_df.columns:
        r = rank_df[rank_df["基金代码"] == code]
        if not r.empty:
            r = r.iloc[0]
            for c in PERIODS:
                row[c] = pd.to_numeric(r.get(c), errors="coerce")
            return
    for c in PERIODS:
        row[c] = np.nan

# =========================================================
# 页面 1：财富持仓分析
# =========================================================
def render_fund_portfolio():
    st.title("财富持仓分析")

    saved = load_state()
    for key, default_fn in [
        ("weights", lambda c: float(saved.get("weights", {}).get(c, 0.0))),
        ("cost_navs", lambda c: float(saved.get("cost_navs", {}).get(c, HOLDINGS.get(c, (0.0, 1.0))[1]))),
        ("buy_amounts", lambda c: float(saved.get("buy_amounts", {}).get(c, HOLDINGS.get(c, (0.0, 1.0))[0]))),
        ("low_navs", lambda c: saved.get("low_navs", {}).get(c)),
    ]:
        if key not in st.session_state:
            st.session_state[key] = {c: default_fn(c) for c in FUNDS_PORTFOLIO}
    if "plan_total_wan" not in st.session_state:
        st.session_state.plan_total_wan = float(saved.get("plan_total_wan", 0.0))

    def persist():
        save_state({
            "weights": st.session_state.weights,
            "cost_navs": st.session_state.cost_navs,
            "buy_amounts": st.session_state.buy_amounts,
            "low_navs": st.session_state.low_navs,
            "plan_total_wan": st.session_state.plan_total_wan,
        })

    plan_total_wan = float(st.session_state.plan_total_wan)
    rank_df = get_fund_rank()

    rows = []
    for code, (name, sector) in FUNDS_PORTFOLIO.items():
        df = get_fund_nav(code)
        if df.empty:
            st.warning(f"{name}（{code}）未获取到净值数据。")
            continue
        buy_amt = float(st.session_state.buy_amounts.get(code, 0.0))
        buy_nav = float(st.session_state.cost_navs.get(code, 1.0))
        latest_nav = df["nav"].iloc[-1]
        low_nav = st.session_state.low_navs.get(code)
        plan_weight = float(st.session_state.weights.get(code, 0.0))
        hold_amt = (buy_amt / buy_nav * latest_nav) if buy_nav > 0 else 0.0
        profit = hold_amt - buy_amt
        profit_rate = (profit / buy_amt * 100) if buy_amt > 0 else np.nan
        plan_buy_wan = plan_total_wan * plan_weight / 100.0
        progress = (buy_amt / (plan_buy_wan * 10000.0) * 100.0) if plan_buy_wan > 0 else np.nan

        row = {
            "基金": f"{code} {name}", "所属板块": sector, "权重": plan_weight,
            "计划买入": plan_buy_wan, "买入进度": progress, "买入金额": buy_amt,
            "持仓金额": hold_amt, "持有收益": profit,
            "低点涨幅": calc_from_low(latest_nav, low_nav), "持有收益率": profit_rate,
        }
        for k, n in zip(DAY_CHANGES, [1, 2, 3, 4, 5]):
            row[k] = calc_recent_daily(df, n)
        fill_rank(row, rank_df, code)
        rows.append(row)

    if not rows:
        st.error("未获取到任何基金净值数据。")
        return

    df_all = pd.DataFrame(rows)
    df_all.insert(df_all.columns.get_loc("权重") + 1, "板块权重", df_all.groupby("所属板块")["权重"].transform("sum"))
    total_buy, total_hold = df_all["买入金额"].sum(), df_all["持仓金额"].sum()
    df_all["买入占比"] = (df_all["买入金额"] / total_buy * 100) if total_buy > 0 else 0.0
    df_all["持仓占比"] = (df_all["持仓金额"] / total_hold * 100) if total_hold > 0 else 0.0

    COLS = ["基金", "所属板块", "权重", "板块权重", "计划买入", "买入进度", "买入金额", "持仓金额", "持有收益",
            "前一日", "前两日", "前三日", "前四日", "前五日",
            "近1周", "近1月", "近3月", "近6月", "近1年",
            "低点涨幅", "持有收益率", "买入占比", "持仓占比"]
    df_all = df_all[COLS]

    total_profit = total_hold - total_buy
    total_profit_rate = (total_profit / total_buy * 100) if total_buy > 0 else np.nan
    total_plan_buy_wan = df_all["计划买入"].sum()
    total_progress = (total_buy / (total_plan_buy_wan * 10000.0) * 100.0) if total_plan_buy_wan > 0 else np.nan

    total_row = {c: np.nan for c in COLS}
    total_row.update({
        "基金": "总计", "所属板块": "-", "权重": df_all["权重"].sum(),
        "板块权重": df_all["板块权重"].sum(), "计划买入": total_plan_buy_wan,
        "买入进度": total_progress, "买入金额": total_buy, "持仓金额": total_hold,
        "持有收益": total_profit, "持有收益率": total_profit_rate,
        "买入占比": 100.0 if total_buy > 0 else 0.0,
        "持仓占比": 100.0 if total_hold > 0 else 0.0,
    })
    df_all = pd.concat([df_all, pd.DataFrame([total_row])], ignore_index=True)

    disp = df_all.copy()
    for c in ["计划买入", "买入金额", "持仓金额", "持有收益"]:
        disp[c] = disp[c] / 10000.0

    sectors = sorted(df_all["所属板块"].dropna().unique().tolist())
    selected = st.multiselect("按所属板块筛选（不选=全部）", options=sectors, default=[])
    view = disp[disp["所属板块"].isin(selected)].reset_index(drop=True) if selected else disp.reset_index(drop=True)

    hide_options = ["板块权重", "权重", "计划买入", "买入进度", "买入金额", "持仓金额", "持有收益"]
    hide_cols = st.multiselect("隐藏列（可多选）", options=hide_options, default=hide_options, placeholder="选择要隐藏的列...")
    if hide_cols:
        view = view.drop(columns=hide_cols)

    fmt = {
        "计划买入": "{:,.2f}万", "买入进度": "{:.0f}%", "买入金额": "{:,.2f}万", "持仓金额": "{:,.2f}万",
        "持有收益": "{:,.2f}万", "持有收益率": "{:.1f}%", "前一日": "{:.2f}%", "前两日": "{:.2f}%",
        "前三日": "{:.2f}%", "前四日": "{:.2f}%", "前五日": "{:.2f}%", "近1周": "{:.2f}%",
        "近1月": "{:.2f}%", "近3月": "{:.2f}%", "近6月": "{:.2f}%", "近1年": "{:.2f}%",
        "低点涨幅": "{:.0f}%", "权重": "{:.1f}%", "板块权重": "{:.1f}%",
        "买入占比": "{:.0f}%", "持仓占比": "{:.0f}%",
    }
    styled = view.style.apply(lambda _: build_fund_style(view), axis=None).format(fmt, na_rep="-")
    st.dataframe(styled, use_container_width=True, hide_index=True, height=max(120, 60 + 38 * len(view)), key="fund_table")

    st.subheader("持仓板块占比分析")
    if total_hold <= 0:
        st.info("请先在下方编辑模块填入买入金额和买入时净值。")
    else:
        sec_hold = df_all[df_all["基金"] != "总计"].groupby("所属板块", as_index=False)["持仓金额"].sum()
        sec_hold = sec_hold[sec_hold["持仓金额"] > 0]
        sec_buy = df_all[df_all["基金"] != "总计"].groupby("所属板块", as_index=False)["买入金额"].sum()
        sec_buy = sec_buy[sec_buy["买入金额"] > 0]

        col1, col2 = st.columns([1, 1])
        for col, df_sec, val_col, title in [
            (col1, sec_hold, "持仓金额", "板块持仓金额占比（饼图）"),
            (col2, sec_buy, "买入金额", "板块买入金额占比（饼图）"),
        ]:
            with col:
                st.markdown(f"**{title}**")
                fig = go.Figure(go.Pie(
                    labels=df_sec["所属板块"], values=df_sec[val_col], hole=0.45, textinfo="label+percent",
                    marker=dict(colors=PIE_COLORS, line=dict(color="#ffffff", width=1.5)), textfont=dict(size=12),
                ))
                fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10),
                                  legend=dict(orientation="h", y=-0.1, x=0.5, xanchor="center"))
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with st.expander("持仓成本、权重与低点净值设置（点击展开/收起）", expanded=True):
        st.number_input("计划买入总计（万元）", min_value=0.0, value=float(st.session_state.plan_total_wan),
                        step=1.0, format="%.2f", key="plan_total_input")
        if abs(float(st.session_state.plan_total_input) - float(st.session_state.plan_total_wan)) > 1e-9:
            st.session_state.plan_total_wan = float(st.session_state.plan_total_input)
            persist()
            st.rerun()

        edit_df = pd.DataFrame([
            {
                "基金代码": c, "基金名称": n,
                "买入金额": st.session_state.buy_amounts.get(c, HOLDINGS.get(c, (0.0, 1.0))[0]),
                "买入时净值": st.session_state.cost_navs.get(c, HOLDINGS.get(c, (0.0, 1.0))[1]),
                "权重": st.session_state.weights.get(c, 0.0),
                "低点净值": st.session_state.low_navs.get(c),
            }
            for c, (n, s) in FUNDS_PORTFOLIO.items()
        ])
        edited = st.data_editor(
            edit_df, use_container_width=True, hide_index=True, disabled=["基金代码", "基金名称"],
            column_config={
                "基金代码": st.column_config.TextColumn("基金代码", width="small"),
                "基金名称": st.column_config.TextColumn("基金名称", width="medium"),
                "买入金额": st.column_config.NumberColumn("买入金额", min_value=0.0, step=0.01, format="%.2f"),
                "买入时净值": st.column_config.NumberColumn("买入时净值", min_value=0.0001, step=0.0001, format="%.4f"),
                "权重": st.column_config.NumberColumn("权重", min_value=0.0, max_value=100.0, step=0.5, format="%.2f%%"),
                "低点净值": st.column_config.NumberColumn("低点净值", min_value=0.0001, step=0.0001, format="%.4f"),
            },
            key="cost_weight_low_editor"
        )
        changed = False
        for _, row in edited.iterrows():
            c = row["基金代码"]
            for field, key, default in [
                ("买入金额", "buy_amounts", 0.0),
                ("买入时净值", "cost_navs", 1.0),
                ("权重", "weights", 0.0),
            ]:
                val = row[field]
                if not pd.isna(val) and abs(float(val) - st.session_state[key].get(c, default)) > 1e-9:
                    st.session_state[key][c] = float(val)
                    changed = True
            ln = row["低点净值"]
            if pd.isna(ln):
                if st.session_state.low_navs.get(c) is not None:
                    st.session_state.low_navs[c] = None
                    changed = True
            elif st.session_state.low_navs.get(c) is None or abs(float(ln) - float(st.session_state.low_navs[c])) > 1e-9:
                st.session_state.low_navs[c] = float(ln)
                changed = True
        if changed:
            persist()
            st.rerun()

    st.caption("数据来源：AKShare（东方财富天天基金），仅供学习参考，不构成投资建议。")

# =========================================================
# 页面 2：自选财富看板
# =========================================================
def render_fund_board():
    st.title("自选财富看板")
    rank_df = get_fund_rank()

    rows = []
    for code, (name, sector, ftype) in FUNDS_BOARD.items():
        df = get_fund_nav(code)
        if df.empty:
            st.warning(f"{name}（{code}）未获取到净值数据。")
            continue
        row = {"基金": f"{code} {name}", "所属板块": sector, "类型": ftype}
        for k, n in zip(DAY_CHANGES, [1, 2, 3, 4, 5]):
            row[k] = calc_recent_daily(df, n)
        fill_rank(row, rank_df, code)
        rows.append(row)

    if not rows:
        st.error("未获取到任何基金净值数据。")
        return

    df_all = pd.DataFrame(rows)
    view = df_all.reset_index(drop=True)

    types = sorted(df_all["类型"].dropna().unique().tolist())
    selected_types = st.multiselect("按类型筛选（不选=全部）", options=types, default=[], key="board_type_filter")
    if selected_types:
        view = view[view["类型"].isin(selected_types)].reset_index(drop=True)

    sectors = sorted(df_all["所属板块"].dropna().unique().tolist())
    selected = st.multiselect("按所属板块筛选（不选=全部）", options=sectors, default=[], key="board_sector_filter")
    if selected:
        view = view[view["所属板块"].isin(selected)].reset_index(drop=True)

    fmt = {c: "{:.2f}%" for c in DAY_CHANGES + PERIODS}
    styled = view.style.apply(lambda _: build_fund_style(view, type_col="类型", hold_cols=False), axis=None).format(fmt, na_rep="-")
    st.dataframe(styled, use_container_width=True, hide_index=True, height=max(120, 60 + 38 * len(view)), key="fund_board_table")
    st.caption("数据来源：AKShare（东方财富天天基金），仅供学习参考，不构成投资建议。")

# =========================================================
# 页面 3：指数监控
# =========================================================
def render_index_page():
    st.title("指数监控面板")
    INDEXES = {"上证指数": "sh000001", "沪深300": "sh000300", "中证500": "sh000905",
               "中证1000": "sh000852", "创业板指": "sz399006", "科创50": "sh000688", "中证红利": "sh000922"}
    IDX_DAY = ["前一日", "前两日", "前三日"]
    IDX_PERIODS = ["近1周", "近1月", "近3月", "近6月", "近1年", "近3年"]
    IDX_PERIOD_DAYS = [5, 21, 63, 126, 252, 756]
    TREND_LABELS, TREND_DAYS = ["近1月", "近3月", "近6月", "近1年"], [21, 63, 126, 252]

    @st.cache_data(ttl=3600)
    def get_index_data(code):
        try:
            df = ak.index_zh_daily_sina(symbol=code)
        except Exception:
            return pd.DataFrame()
        if df is None or df.empty:
            return pd.DataFrame()
        df = df[["date", "close"]].copy()
        df["date"] = pd.to_datetime(df["date"])
        df["close"] = pd.to_numeric(df["close"], errors="coerce")
        return df.dropna().sort_values("date").reset_index(drop=True)

    def calc_change(df, n):
        if len(df) <= n:
            return np.nan
        latest, past = df["close"].iloc[-1], df["close"].iloc[-1 - n]
        return (latest - past) / past * 100 if past and not pd.isna(past) else np.nan

    def calc_recent(df, k):
        if len(df) < k + 1:
            return np.nan
        latest, past = df["close"].iloc[-1], df["close"].iloc[-1 - k]
        return (latest - past) / past * 100 if past and not pd.isna(past) else np.nan

    rows, spark_data = [], []
    for name, code in INDEXES.items():
        df = get_index_data(code)
        if df.empty:
            st.warning(f"{name}（{code}）未获取到数据。")
            continue
        row = {"指数": name, "最新收盘": round(df["close"].iloc[-1], 2)}
        for k, n in zip(IDX_DAY, [1, 2, 3]):
            row[k] = calc_recent(df, n)
        for k, n in zip(IDX_PERIODS, IDX_PERIOD_DAYS):
            row[k] = calc_change(df, n)
        rows.append(row)
        spark_data.append((name, df))

    if not rows:
        st.error("未获取到任何指数数据。")
        return

    df_all = pd.DataFrame(rows)

    def build_idx_style(df_raw):
        styles = pd.DataFrame("", index=df_raw.index, columns=df_raw.columns)
        for i in df_raw.index:
            styles.at[i, "指数"] = "font-size: 12px; font-weight: 600;"
            styles.at[i, "最新收盘"] = "font-weight: 500;"
        for col in IDX_DAY:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if not pd.isna(raw):
                    styles.at[i, col] = font_color_only(raw)
        for col in IDX_PERIODS:
            for i in df_raw.index:
                raw = df_raw.at[i, col]
                if pd.isna(raw):
                    continue
                cap = 10.0 if col in ["近1周", "近1月"] else (25.0 if col in ["近3月", "近6月"] else 60.0)
                styles.at[i, col] = ref_color(raw, cap)
        return styles

    fmt = {c: "{:.2f}%" for c in IDX_DAY + IDX_PERIODS}
    styled = df_all.style.apply(lambda _: build_idx_style(df_all), axis=None).format(fmt, na_rep="-")
    st.dataframe(styled, use_container_width=True, hide_index=True, height=max(120, 60 + 38 * len(df_all)), key="index_table")

    st.subheader("区间走势")
    for name, df in spark_data:
        st.markdown(f"**{name}**")
        cols = st.columns(4)
        for i, (days, label) in enumerate(zip(TREND_DAYS, TREND_LABELS)):
            sub = df.tail(days)
            if len(sub) >= 2:
                chg = (sub["close"].iloc[-1] - sub["close"].iloc[0]) / sub["close"].iloc[0] * 100
                line_color = RED if chg >= 0 else GREEN
            else:
                line_color = "#888888"
            fig = go.Figure(go.Scatter(x=sub["date"], y=sub["close"], mode="lines", line=dict(width=1.6, color=line_color)))
            fig.update_layout(height=65, margin=dict(l=0, r=0, t=0, b=0), xaxis=dict(visible=False), yaxis=dict(visible=False),
                              showlegend=False, plot_bgcolor="white", paper_bgcolor="white")
            with cols[i]:
                st.caption(label)
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# ========== 渲染 ==========
if page == "财富持仓分析":
    render_fund_portfolio()
elif page == "自选财富看板":
    render_fund_board()
else:
    render_index_page()