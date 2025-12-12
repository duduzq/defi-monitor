import requests
import pandas as pd
import streamlit as st

# --- 配置部分 ---
POOLS_URL = "https://yields.llama.fi/pools"
CHART_URL_TEMPLATE = "https://yields.llama.fi/chart/{pool_id}"

# --- 1. 获取所有矿池快照 ---
@st.cache_data(ttl=300)
def fetch_defi_data():
    try:
        response = requests.get(POOLS_URL)
        response.raise_for_status()
        data = response.json()
        df = pd.DataFrame(data['data'])
        return df
    except Exception as e:
        st.error(f"数据获取失败: {e}")
        return pd.DataFrame()

# --- 2. 获取单个矿池的历史数据 (新功能) ---
@st.cache_data(ttl=300)
def fetch_pool_history(pool_id):
    try:
        url = CHART_URL_TEMPLATE.format(pool_id=pool_id)
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()

        # 这里的 API 返回的是一个列表，包含 timestamp, tvlUsd, apy 等
        df = pd.DataFrame(data['data'])

        # 处理时间格式
        df['date'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('date') # 把时间设为索引，方便画图
        return df
    except Exception as e:
        st.error(f"历史数据获取失败: {e}")
        return pd.DataFrame()

# --- 3. 数据清洗函数 ---
def process_data(df, min_apy, min_tvl, chain_filter):
    # 只要核心字段，保留 'pool' (ID) 用于后续查询详情
    cols = ['pool', 'project', 'symbol', 'chain', 'apy', 'tvlUsd', 'apyPct7D']
    available_cols = [c for c in cols if c in df.columns]
    df = df[available_cols].copy()

    # 过滤
    df = df[df['tvlUsd'] >= min_tvl]
    df = df[df['apy'] >= min_apy]

    if chain_filter and chain_filter != "All":
        df = df[df['chain'] == chain_filter]

    return df

# --- 主程序 ---
def main():
    st.set_page_config(page_title="DeFi 猎手 Pro版", layout="wide")
    st.title("🚀 DeFi Yield Hunter (Pro版)")
    st.caption("现在支持查看 **历史走势** 了！无需数据库，直接白嫖 DefiLlama 历史存档。")

    # 1. 获取基础数据
    with st.spinner('正在扫描全网矿池...'):
        raw_df = fetch_defi_data()

    if raw_df.empty:
        st.warning("暂无数据")
        return

    # 2. 侧边栏：筛选条件
    with st.sidebar:
        st.header("🎯 第一步：筛选")
        min_apy = st.slider("最小 APY (%)", 0, 100, 20)
        min_tvl_millions = st.number_input("最小 TVL (百万美元)", 0.1, 100.0, 1.0)

        all_chains = ["All"] + sorted(raw_df['chain'].unique().tolist())
        selected_chain = st.selectbox("选择公链", all_chains)

        st.markdown("---")
        st.header("📈 第二步：看走势")

        # 先执行筛选
        filtered_df = process_data(raw_df, min_apy, min_tvl_millions * 1_000_000, selected_chain)

        # 让用户选择具体的矿池 (格式: 项目 - 代币)
        # 制作一个方便阅读的标签列表
        if not filtered_df.empty:
            pool_options = filtered_df.apply(
                lambda x: f"{x['project']} - {x['symbol']} ({x['chain']})", axis=1
            ).tolist()

            # 下拉框选择
            selected_option = st.selectbox("选择一个矿池查看详情", pool_options)

            # 找到对应的 pool_id
            selected_index = pool_options.index(selected_option)
            selected_pool_id = filtered_df.iloc[selected_index]['pool']
            selected_pool_name = selected_option
        else:
            selected_pool_id = None

    # 3. 页面主体显示

    # 如果选中了矿池，先显示它的走势图
    if selected_pool_id:
        st.subheader(f"📊 历史走势分析: {selected_pool_name}")

        with st.spinner(f'正在拉取 {selected_pool_name} 的历史数据...'):
            history_df = fetch_pool_history(selected_pool_id)

        if not history_df.empty:
            # 创建两列，左边看 APY，右边看 TVL
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("### 💸 APY 走势 (收益率)")
                st.line_chart(history_df['apy'], color="#FF4B4B") # 红色线

            with col2:
                st.markdown("### 💰 TVL 走势 (锁仓量)")
                st.line_chart(history_df['tvlUsd'], color="#29B5E8") # 蓝色线

            with st.expander("查看详细历史数据表格"):
                st.dataframe(history_df.sort_index(ascending=False))
        else:
            st.warning("该矿池暂无历史数据。")

        st.divider() # 分割线

    # 4. 显示筛选结果大表
    st.subheader(f"🔍 筛选清单 ({len(filtered_df)} 个)")

    # 简单的表格展示
    st.dataframe(
        filtered_df.style.format({
            "tvlUsd": "${:,.0f}",
            "apy": "{:.2f}%",
            "apyPct7D": "{:.2f}%"
        }),
        use_container_width=True
    )

if __name__ == "__main__":
    main()