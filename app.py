import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# 1. 페이지 설정
st.set_page_config(page_title="미국주식 종합 분석 대시보드", layout="wide")
st.title("📈 미국주식 종합 분석 대시보드")

# --- [즐겨찾기 세션 상태 초기화] ---
if "favorites" not in st.session_state:
    st.session_state.favorites = ["AAPL", "MSFT", "NVDA", "TSLA"]

# 2. 사이드바 - 즐겨찾기, 검색, 차트 주기 및 거시경제 지표
st.sidebar.header("⭐ 즐겨찾기 목록")
cols_fav = st.sidebar.columns(2)
selected_fav = None
for i, fav_ticker in enumerate(st.session_state.favorites):
    col = cols_fav[i % 2]
    if col.button(fav_ticker, key=f"btn_{fav_ticker}"):
        selected_fav = fav_ticker

st.sidebar.markdown("---")
st.sidebar.header("🔍 검색 설정")

default_ticker = selected_fav if selected_fav else "AAPL"
ticker_symbol = st.sidebar.text_input("미국주식 티커 입력", default_ticker).upper()

col_add, col_del = st.sidebar.columns(2)
if col_add.button("⭐ 즐겨찾기 추가"):
    if ticker_symbol not in st.session_state.favorites:
        st.session_state.favorites.append(ticker_symbol)
        st.rerun()

if col_del.button("❌ 즐겨찾기 삭제"):
    if ticker_symbol in st.session_state.favorites:
        st.session_state.favorites.remove(ticker_symbol)
        st.rerun()

# 차트 조회 기간 및 봉 주기 선택 (일봉/주봉/월봉)
period_choice = st.sidebar.selectbox("차트 조회 기간", ["6m", "1y", "2y", "5y"], index=1)
timeframe = st.sidebar.selectbox("차트 주기 (봉)", ["일봉 (Daily)", "주봉 (Weekly)", "월봉 (Monthly)"], index=0)

# timeframe 매핑
interval_map = {
    "일봉 (Daily)": "1d",
    "주봉 (Weekly)": "1wk",
    "월봉 (Monthly)": "1mo"
}
selected_interval = interval_map[timeframe]

# --- [사이드바 하단: 거시경제(Macro) 지표] ---
st.sidebar.markdown("---")
st.sidebar.header("🌐 거시경제 지표 (Macro)")
try:
    usdkrw = yf.Ticker("KRW=X").history(period="1d")['Close'].iloc[-1]
    tnx = yf.Ticker("^TNX").history(period="1d")['Close'].iloc[-1] # 미국 10년물 국채 금리
    
    st.sidebar.metric("원/달러 환율", f"₩{usdkrw:,.1f}")
    st.sidebar.metric("미국 국채 10년물 금리", f"{tnx:.2f}%")
except:
    st.sidebar.info("Macro 지표를 불러오는 중...")

ticker = yf.Ticker(ticker_symbol)

try:
    info = ticker.info
    
    # --- [섹션 1] 기업 기본 정보 및 현재 지표 ---
    st.subheader(f"📌 {info.get('shortName', ticker_symbol)} ({ticker_symbol}) 주요 지표")
    
    col1, col2, col3, col4 = st.columns(4)
    pe_ratio = info.get('trailingPE', 'N/A')
    pb_ratio = info.get('priceToBook', 'N/A')
    ps_ratio = info.get('priceToSalesTrailing12Months', 'N/A')
    
    col1.metric("현재 주가", f"${info.get('currentPrice', 'N/A')}")
    col2.metric("PER (주가수익비율)", f"{pe_ratio:.2f}" if isinstance(pe_ratio, (int, float)) else pe_ratio)
    col3.metric("PBR (주가지산비율)", f"{pb_ratio:.2f}" if isinstance(pb_ratio, (int, float)) else pb_ratio)
    col4.metric("PSR (주가매출비율)", f"{ps_ratio:.2f}" if isinstance(ps_ratio, (int, float)) else ps_ratio)

    st.markdown("---")

    # --- [섹션 2] 기술적 분석 차트 (일봉/주봉/월봉 반영) ---
    st.subheader(f"📉 기술적 분석 차트 [{timeframe}] (주가 / 스토캐스틱 / 거래량)")
    hist = ticker.history(period=period_choice, interval=selected_interval)
    
    if not hist.empty:
        # 이동평균선
        hist['MA20'] = hist['Close'].rolling(window=20).mean()
        hist['MA60'] = hist['Close'].rolling(window=60).mean()
        hist['MA120'] = hist['Close'].rolling(window=120).mean()
        
        # 스토캐스틱
        n, m, t = 14, 3, 3
        low_min = hist['Low'].rolling(window=n).min()
        high_max = hist['High'].rolling(window=n).max()
        fast_k = 100 * ((hist['Close'] - low_min) / (high_max - low_min))
        hist['Stoch_%K'] = fast_k.rolling(window=m).mean()
        hist['Stoch_%D'] = hist['Stoch_%K'].rolling(window=t).mean()

        # 1. 주가 & 이동평균선 차트
        st.markdown(f"**1️⃣ 주가 & 이동평균선 ({timeframe})**")
        st.line_chart(hist[['Close', 'MA20', 'MA60', 'MA120']])
        
        # 2. 스토캐스틱 차트
        st.markdown("**2️⃣ 스토캐스틱 (Stochastic Oscillator)**")
        st.line_chart(hist[['Stoch_%K', 'Stoch_%D']].dropna())
        
        # 3. 거래량 차트
        st.markdown("**3️⃣ 거래량 (Volume)**")
        st.bar_chart(hist['Volume'])
    else:
        st.warning("주가 데이터를 불러올 수 없습니다.")

    st.markdown("---")

    # --- [섹션 3] 주가 & PER / PBR / PSR 이중 축 복합 차트 및 고점 분석 ---
    st.subheader("📉 주가 vs PER / PBR / PSR 매칭 추이 및 고점 분석")
    
    eps = info.get('trailingEps')
    book_value = info.get('bookValue')
    shares_outstanding = info.get('sharesOutstanding')
    total_revenue = info.get('totalRevenue')
    sps = (total_revenue / shares_outstanding) if total_revenue and shares_outstanding else None
    
    if eps and book_value and sps and eps > 0 and book_value > 0 and sps > 0 and not hist.empty:
        hist['PER'] = hist['Close'] / eps
        hist['PBR'] = hist['Close'] / book_value
        hist['PSR'] = hist['Close'] / sps
        
        tab_per, tab_pbr, tab_psr = st.tabs(["주가 & PER 매칭", "주가 & PBR 매칭", "주가 & PSR 매칭"])
        
        # 이중 축 그래프 그리기 함수
        def create_dual_axis_chart(df, indicator_col, indicator_name):
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            # 주가 (좌측 축)
            fig.add_trace(
                go.Scatter(x=df.index, y=df['Close'], name="주가 ($)", line=dict(color='blue', width=2)),
                secondary_y=False
            )
            # 밸류에이션 지표 (우측 축)
            fig.add_trace(
                go.Scatter(x=df.index, y=df[indicator_col], name=f"{indicator_name}", line=dict(color='orange', width=2, dash='dot')),
                secondary_y=True
            )
            fig.update_layout(title_text=f"주가 vs {indicator_name} 변동 추이", hovermode="x unified")
            fig.update_yaxes(title_text="주가 ($)", secondary_y=False)
            fig.update_yaxes(title_text=f"{indicator_name}", secondary_y=True)
            return fig

        with tab_per:
            st.plotly_chart(create_dual_axis_chart(hist, 'PER', 'PER'), use_container_width=True)
        with tab_pbr:
            st.plotly_chart(create_dual_axis_chart(hist, 'PBR', 'PBR'), use_container_width=True)
        with tab_psr:
            st.plotly_chart(create_dual_axis_chart(hist, 'PSR', 'PSR'), use_container_width=True)

        # --- 최근 10개 주가 고점 시점에서의 밸류에이션 지표 표 ---
        st.markdown("📋 **최근 주가 고점 TOP 10 시점에서의 밸류에이션 지표 (PER / PBR / PSR)**")
        
        # 주가 기준 상위 10개 날짜 추출
        top10_highs = hist.sort_values(by='Close', ascending=False).head(10).sort_index(ascending=False)
        
        top10_df = pd.DataFrame({
            '날짜': top10_highs.index.strftime('%Y-%m-%d'),
            '고점 주가 ($)': top10_highs['Close'],
            '당시 PER': top10_highs['PER'],
            '당시 PBR': top10_highs['PBR'],
            '당시 PSR': top10_highs['PSR']
        })
        
        st.dataframe(
            top10_df.style.format({
                '고점 주가 ($)': '${:.2f}',
                '당시 PER': '{:.2f}',
                '당시 PBR': '{:.2f}',
                '당시 PSR': '{:.2f}'
            }),
            use_container_width=True
        )
    else:
        st.info("과거 PER/PBR/PSR 데이터를 계산하기 위한 지표(EPS/BPS/SPS) 정보가 부족합니다.")

    st.markdown("---")

    # --- [섹션 4] 실적 추이 (매출, 영업이익, CAPEX + 증감률 표) ---
    st.subheader("📊 상세 실적 분석 (매출 / 영업이익 / CAPEX)")
    freq = st.radio("실적 주기 선택", ["연간 (Annual)", "분기별 (Quarterly)"], horizontal=True)
    
    financials = ticker.financials if freq == "연간 (Annual)" else ticker.quarterly_financials
    cashflow = ticker.cashflow if freq == "연간 (Annual)" else ticker.quarterly_cashflow
        
    if not financials.empty and not cashflow.empty:
        df_fin = financials.T
        df_cf = cashflow.T
        
        revenue_col = [c for c in df_fin.columns if 'Total Revenue' in c or 'Revenue' in c]
        op_col = [c for c in df_fin.columns if 'Operating Income' in c]
        capex_col = [c for c in df_cf.columns if 'Capital Expenditure' in c or 'Capital Expenditures' in c]
        
        if revenue_col and op_col:
            res_df = pd.DataFrame({
                '매출액 ($B)': df_fin[revenue_col[0]] / 1e9,
                '영업이익 ($B)': df_fin[op_col[0]] / 1e9
            })
            
            if capex_col:
                res_df['CAPEX ($B)'] = df_cf[capex_col[0]].abs() / 1e9
            
            res_df = res_df.sort_index()
            res_df['매출액 증감률 (%)'] = res_df['매출액 ($B)'].pct_change() * 100
            res_df['영업이익 증감률 (%)'] = res_df['영업이익 ($B)'].pct_change() * 100
            
            st.bar_chart(res_df[['매출액 ($B)', '영업이익 ($B)']])
            
            st.markdown("📋 **상세 실적 및 증감률 표 (단위: $1B = 10억 달러)**")
            
            formatted_df = res_df.copy()
            st.dataframe(
                formatted_df.style.format({
                    '매출액 ($B)': '${:.2f}B',
                    '영업이익 ($B)': '${:.2f}B',
                    'CAPEX ($B)': '${:.2f}B',
                    '매출액 증감률 (%)': '{:+.2f}%',
                    '영업이익 증감률 (%)': '{:+.2f}%'
                }),
                use_container_width=True
            )
        else:
            st.warning("상세 손익계산서 항목을 불러올 수 없습니다.")
    else:
        st.info("제공되는 재무제표 데이터가 없습니다.")

    st.markdown("---")

    # --- [섹션 5] Macro 상세 차트 (환율 & 미국 채권 금리) ---
    st.subheader("🌐 거시경제(Macro) 상세 차트")
    tab_m1, tab_m2 = st.tabs(["원/달러 환율 추이", "미국 10년물 국채 금리 추이"])
    
    with tab_m1:
        krw_hist = yf.Ticker("KRW=X").history(period="1y")['Close']
        st.line_chart(krw_hist)
        st.caption("* 최근 1년 원/달러(USD/KRW) 환율 추이")
        
    with tab_m2:
        tnx_hist = yf.Ticker("^TNX").history(period="1y")['Close']
        st.line_chart(tnx_hist)
        st.caption("* 최근 1년 미국 10년물 국채 금리(%) 추이")

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")