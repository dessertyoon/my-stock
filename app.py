import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# 페이지 설정
st.set_page_config(
    page_title="MyStock - 주식 & 거시경제 대시보드",
    page_icon="📈",
    layout="wide"
)

# 커스텀 스타일링
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #64748B;
        margin-bottom: 2rem;
    }
    .recommend-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 18px;
        margin-bottom: 15px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">📈 MyStock 통합 분석 대시보드</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">기술적 지표(120/200 이평선, 스토캐스틱), 밸류에이션 분석 및 주간 자동 업데이트 저평가 미국주식 스크리닝</div>', unsafe_allow_html=True)

# ---------------------------------------------------------
# 한글 기업명 - 티커 매핑 사전
# ---------------------------------------------------------
KOREAN_NAME_TO_TICKER = {
    # 미국 주요 종목
    "엔비디아": "NVDA", "애플": "AAPL", "마이크로소프트": "MSFT", "아마존": "AMZN",
    "알파벳": "GOOGL", "구글": "GOOGL", "메타": "META", "테슬라": "TSLA",
    "브로드컴": "AVGO", "일라이릴리": "LLY", "코스트코": "COST", "넷플릭스": "NFLX",
    "AMD": "AMD", "에이엠디": "AMD", "인텔": "INTC", "팔란티어": "PLTR",
    "아이온큐": "IONQ", "슈퍼마이크로컴퓨터": "SMCI", "퀄컴": "QCOM", "ASML": "ASML",
    "마이크론": "MU", "우버": "UBER", "어플라이드머티리얼즈": "AMAT",
    
    # 한국 주요 종목
    "삼성전자": "005930.KS", "SK하이닉스": "000660.KS", "하이닉스": "000660.KS",
    "LG에너지솔루션": "373220.KS", "삼성바이오로직스": "207940.KS", "현대차": "005380.KS",
    "기아": "000270.KS", "셀트리온": "068270.KS", "KB금융": "105560.KS",
    "NAVER": "035420.KS", "네이버": "035420.KS", "카카오": "035720.KS"
}

def resolve_ticker(user_input):
    """한글/영문 입력값을 받아서 적절한 Ticker 스트링으로 반환"""
    clean_input = user_input.strip()
    if clean_input in KOREAN_NAME_TO_TICKER:
        return KOREAN_NAME_TO_TICKER[clean_input], clean_input
    return clean_input.upper(), clean_input.upper()

# ---------------------------------------------------------
# 데이터 수집 및 기술적 지표 계산 함수
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_stock_data(ticker, period="5y", interval="1d"):
    """주식 가격 데이터 수집 및 이평선/스토캐스틱 산출"""
    try:
        t = yf.Ticker(ticker)
        data = t.history(period=period, interval=interval)
        if data.empty:
            return None
        if data.index.tz is not None:
            data.index = data.index.tz_localize(None)
            
        # 이동평균선 계산
        data['MA20'] = data['Close'].rolling(window=20).mean()
        data['MA60'] = data['Close'].rolling(window=60).mean()
        data['MA120'] = data['Close'].rolling(window=120).mean()
        data['MA200'] = data['Close'].rolling(window=200).mean()
        
        # 스토캐스틱 슬로우 계산 (14, 3, 3)
        n, k_period, d_period = 14, 3, 3
        low_min = data['Low'].rolling(window=n).min()
        high_max = data['High'].rolling(window=n).max()
        
        fast_k = 100 * ((data['Close'] - low_min) / (high_max - low_min + 1e-9))
        data['Stoch_%K'] = fast_k.rolling(window=k_period).mean()
        data['Stoch_%D'] = data['Stoch_%K'].rolling(window=d_period).mean()
        
        return data
    except Exception:
        return None

@st.cache_data(ttl=3600)
def get_macro_data(period="5y"):
    """거시경제 지표 데이터 수집"""
    tickers = {
        'S&P 500': '^GSPC',
        '미국 10년물 국채금리': '^TNX',
        '원/달러 환율': 'KRW=X',
        'WTI 원유': 'CL=F',
        '금 선물': 'GC=F',
        'VIX 변동성지수': '^VIX'
    }
    df_dict = {}
    for name, symbol in tickers.items():
        try:
            hist = yf.Ticker(symbol).history(period=period, interval='1d')
            if not hist.empty:
                if hist.index.tz is not None:
                    hist.index = hist.index.tz_localize(None)
                df_dict[name] = hist['Close']
        except Exception:
            pass
            
    df = pd.DataFrame(df_dict)
    df = df.ffill().bfill()
    return df

@st.cache_data(ttl=3600)
def get_earnings_dates(ticker):
    """실적 발표 날짜 수집"""
    dates_set = set()
    try:
        t = yf.Ticker(ticker)
        try:
            ed = t.earnings_dates
            if ed is not None and not ed.empty:
                for d in ed.index:
                    d_naive = d.tz_localize(None).to_pydatetime() if hasattr(d, 'tz_localize') and d.tz else d.to_pydatetime()
                    dates_set.add(d_naive.date())
        except Exception:
            pass

        try:
            qf = t.quarterly_financials
            if qf is not None and not qf.empty:
                for d in qf.columns:
                    d_naive = d.tz_localize(None).to_pydatetime() if hasattr(d, 'tz_localize') and d.tz else d.to_pydatetime()
                    dates_set.add(d_naive.date())
        except Exception:
            pass
    except Exception:
        pass
        
    return sorted(list(dates_set))

# ---------------------------------------------------------
# 주 1회(7일 = 604,800초) 캐시 갱신 - 미국 우량주 실시간 스크리닝 함수
# ---------------------------------------------------------
US_VALUATION_CANDIDATES = [
    {"ticker": "GOOGL", "name": "알파벳 (Google)", "sector": "커뮤니케이션 / AI", "point": "빅테크 중 상대적 저PER + 클라우드 고성장 및 검색 시장 독점"},
    {"ticker": "AMAT", "name": "어플라이드 머티리얼즈", "sector": "반도체 장비", "point": "세계 1위 전공정 반도체 장비 + HBM 및 AI 칩 증설 최대 수혜"},
    {"ticker": "QCOM", "name": "퀄컴", "sector": "팹리스 반도체", "point": "On-Device AI 스마트폰 및 AI PC(스냅드래곤 X) 시장 신규 확장"},
    {"ticker": "META", "name": "메타 플랫폼스", "sector": "소셜미디어 / AI", "point": "AI 추천 알고리즘으로 광고 효율 극대화 및 강력한 영업이익률"},
    {"ticker": "MU", "name": "마이크론 테크놀로지", "sector": "메모리 반도체", "point": "HBM3E 공급 본격화에 따른 영업이익 폭발적 흑자 전환 및 성장"},
    {"ticker": "UBER", "name": "우버 테크놀로지스", "sector": "모빌리티 / 플랫폼", "point": "모빌리티 & 배달 독점력 바탕 잉여현금흐름(FCF) 급증 및 흑자 정착"}
]

@st.cache_data(ttl=604800)  # 604,800초 = 7일 (1주일 단위로 자동 업데이트)
def fetch_us_weekly_recommendations():
    """야후 파이낸스에서 실시간 재무 지표를 불러와 주간 업데이트 데이터 생성"""
    results = []
    for item in US_VALUATION_CANDIDATES:
        ticker = item["ticker"]
        try:
            t = yf.Ticker(ticker)
            info = t.info
            
            pe = info.get('trailingPE', None)
            forward_pe = info.get('forwardPE', None)
            ps = info.get('priceToSalesTrailing12Months', None)
            rev_growth = info.get('revenueGrowth', None)
            operating_margins = info.get('operatingMargins', None)
            
            pe_str = f"{pe:.1f}배" if pe else "N/A"
            fpe_str = f"{forward_pe:.1f}배" if forward_pe else "N/A"
            ps_str = f"{ps:.1f}배" if ps else "N/A"
            growth_str = f"{rev_growth * 100:+.1f}%" if rev_growth else "N/A"
            margin_str = f"{operating_margins * 100:.1f}%" if operating_margins else "N/A"
            
            results.append({
                "ticker": ticker,
                "name": item["name"],
                "sector": item["sector"],
                "pe": pe_str,
                "forward_pe": fpe_str,
                "ps": ps_str,
                "rev_growth": growth_str,
                "op_margin": margin_str,
                "point": item["point"],
                "update_time": datetime.now().strftime("%Y-%m-%d %H:%M")
            })
        except Exception:
            results.append({
                "ticker": ticker,
                "name": item["name"],
                "sector": item["sector"],
                "pe": "N/A", "forward_pe": "N/A", "ps": "N/A",
                "rev_growth": "N/A", "op_margin": "N/A",
                "point": item["point"],
                "update_time": datetime.now().strftime("%Y-%m-%d %H:%M")
            })
    return results

PRESET_TICKERS = {
    "직접 검색 입력": "CUSTOM",
    "엔비디아 (NVDA)": "NVDA",
    "애플 (AAPL)": "AAPL",
    "마이크로소프트 (MSFT)": "MSFT",
    "아마존 (AMZN)": "AMZN",
    "알파벳 (GOOGL)": "GOOGL",
    "메타 (META)": "META",
    "테슬라 (TSLA)": "TSLA",
    "삼성전자 (005930.KS)": "005930.KS",
    "SK하이닉스 (000660.KS)": "000660.KS"
}

# ---------------------------------------------------------
# 탭 구성
# ---------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 1. 기본 차트 (이평선 & 스토캐스틱)", 
    "🌐 2. 거시경제 상세 차트 (S&P 500 & 환율)", 
    "🏆 3. 종목별 밸류에이션 추이 & 실적발표",
    "💡 4. 미국 저평가 & 고성장 추천 (주간 업데이트)"
])

# =========================================================
# TAB 1: 기본 차트
# =========================================================
with tab1:
    st.subheader("📌 개별 종목 주가 차트 (기술적 보조지표 포함)")
    
    col_input1, col_input2, col_input3 = st.columns([2, 1, 1])
    
    with col_input1:
        user_entry = st.text_input(
            "기업명 또는 티커(Ticker) 입력", 
            value="엔비디아", 
            key="tab1_search",
            help="예: 엔비디아, 삼성전자, AAPL, TSLA, 005930.KS"
        )
        resolved_ticker, display_name = resolve_ticker(user_entry)
        if resolved_ticker != user_entry.upper():
            st.caption(f"🔍 검색 연결: **{user_entry}** ➔ **{resolved_ticker}**")
            
    with col_input2:
        timeframe = st.selectbox(
            "주기 선택", 
            options=["일봉 (Daily)", "주봉 (Weekly)", "월봉 (Monthly)"],
            index=0
        )
    
    with col_input3:
        period_options = {
            "일봉 (Daily)": ["6mo", "1y", "2y", "5y"],
            "주봉 (Weekly)": ["1y", "2y", "5y", "10y"],
            "월봉 (Monthly)": ["2y", "5y", "10y", "max"]
        }
        selected_period = st.selectbox("조회 기간", options=period_options[timeframe], index=3)
    
    interval_map = {
        "일봉 (Daily)": "1d",
        "주봉 (Weekly)": "1wk",
        "월봉 (Monthly)": "1mo"
    }
    
    df_stock = get_stock_data(resolved_ticker, selected_period, interval_map[timeframe])
    
    if df_stock is not None and not df_stock.empty:
        fig = make_subplots(
            rows=3, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.04, 
            row_heights=[0.55, 0.20, 0.25],
            subplot_titles=(f"{display_name} ({resolved_ticker}) 주가 & 이동평균선", "거래량", "스토캐스틱 슬로우 (%K, %D)")
        )
        
        # 1. 캔들 차트
        fig.add_trace(go.Candlestick(
            x=df_stock.index, open=df_stock['Open'], high=df_stock['High'],
            low=df_stock['Low'], close=df_stock['Close'], name="OHLC"
        ), row=1, col=1)
        
        # 이동평균선
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA20'], mode='lines', name='20선', line=dict(color='orange', width=1.2)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA60'], mode='lines', name='60선', line=dict(color='purple', width=1.2)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA120'], mode='lines', name='120선', line=dict(color='green', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA200'], mode='lines', name='200선', line=dict(color='red', width=1.8)), row=1, col=1)
        
        # 2. 거래량 차트
        colors = ['red' if row['Open'] - row['Close'] >= 0 else 'green' for _, row in df_stock.iterrows()]
        fig.add_trace(go.Bar(x=df_stock.index, y=df_stock['Volume'], name="Volume", marker_color=colors, showlegend=False), row=2, col=1)
        
        # 3. 스토캐스틱 차트
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['Stoch_%K'], mode='lines', name='%K', line=dict(color='#2563EB', width=1.5)), row=3, col=1)
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['Stoch_%D'], mode='lines', name='%D', line=dict(color='#DC2626', width=1.5, dash='dot')), row=3, col=1)
        
        fig.add_hline(y=80, line_dash="dash", line_color="gray", line_width=1, row=3, col=1)
        fig.add_hline(y=20, line_dash="dash", line_color="gray", line_width=1, row=3, col=1)
        
        fig.update_layout(height=720, xaxis_rangeslider_visible=False, margin=dict(l=20, r=20, t=40, b=20), hovermode="x unified")
        fig.update_yaxes(range=[0, 100], row=3, col=1)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.error(f"'{user_entry}'({resolved_ticker}) 데이터를 불러올 수 없습니다. 입력값을 확인해 주세요.")

# =========================================================
# TAB 2: 거시경제 상세 차트
# =========================================================
with tab2:
    st.subheader("🌐 주요 거시경제 지표 분석 (최근 5년 데이터)")
    macro_period = st.select_slider("거시경제 데이터 기간 선택", options=["1y", "2y", "3y", "5y", "10y"], value="5y")
    df_macro = get_macro_data(period=macro_period)
    
    if df_macro is not None and not df_macro.empty:
        col_m1, col_m2 = st.columns([1, 2.5])
        with col_m1:
            chart_type = st.radio("차트 모드 선택", ["상대 수익률 추이 (기준점=100)", "지표별 이중 축 비교"])
            selected_indicators = st.multiselect("비교할 지표 선택", options=list(df_macro.columns), default=["S&P 500", "원/달러 환율", "미국 10년물 국채금리"])
        
        with col_m2:
            if selected_indicators:
                fig_macro = go.Figure()
                if chart_type == "상대 수익률 추이 (기준점=100)":
                    for col in selected_indicators:
                        if col in df_macro.columns and not df_macro[col].dropna().empty:
                            valid_series = df_macro[col].dropna()
                            norm_series = (valid_series / valid_series.iloc[0]) * 100
                            width = 3 if col == "S&P 500" else 1.5
                            fig_macro.add_trace(go.Scatter(x=norm_series.index, y=norm_series, mode='lines', name=col, line=dict(width=width)))
                    fig_macro.update_layout(title=f"지표별 상대 변동 추이 (최근 {macro_period} 기준점 = 100)", yaxis_title="정규화 지수", height=520, hovermode="x unified")
                else:
                    primary_target = "S&P 500" if "S&P 500" in selected_indicators else selected_indicators[0]
                    secondary_targets = [c for c in selected_indicators if c != primary_target]
                    fig_macro = make_subplots(specs=[[{"secondary_y": True}]])
                    
                    if primary_target in df_macro.columns:
                        fig_macro.add_trace(go.Scatter(x=df_macro.index, y=df_macro[primary_target], name=primary_target, line=dict(color='#1E40AF', width=2.5)), secondary_y=False)
                    
                    colors = ['#DC2626', '#16A34A', '#D97706', '#9333EA', '#0891B2']
                    for idx, sec in enumerate(secondary_targets):
                        if sec in df_macro.columns:
                            fig_macro.add_trace(go.Scatter(x=df_macro.index, y=df_macro[sec], name=sec, line=dict(color=colors[idx % len(colors)], dash='dash')), secondary_y=True)
                    
                    fig_macro.update_layout(title=f"{primary_target} (좌) vs 선택 지표 (우) 비교 차트", height=520, hovermode="x unified")
                    fig_macro.update_yaxes(title_text=primary_target, secondary_y=False)
                    fig_macro.update_yaxes(title_text="기타 지표 값", secondary_y=True)
                
                st.plotly_chart(fig_macro, use_container_width=True)
            else:
                st.warning("하나 이상의 지표를 선택해 주세요.")

# =========================================================
# TAB 3: 전 종목 검색 밸류에이션 추이 & 실적발표
# =========================================================
with tab3:
    st.subheader("🏆 전 종목 밸류에이션(PER/PSR/PBR) 추이 & 실적발표 분석")
    col_t1, col_t2 = st.columns([1, 2.5])
    
    with col_t1:
        preset_choice = st.selectbox("빠른 종목 선택", list(PRESET_TICKERS.keys()))
        search_input = st.text_input("기업명 또는 티커 입력", value="엔비디아", key="tab3_custom_search") if preset_choice == "직접 검색 입력" else PRESET_TICKERS[preset_choice]
        target_ticker, target_display = resolve_ticker(search_input)
        
        top10_period = st.selectbox("조회 기간 선택", ["1y", "2y", "3y", "5y"], index=3, key="tab3_period")
        selected_val_metric = st.radio("함께 비교할 밸류에이션 지표", options=["PER (주가수익비율 추정)", "PSR (주가매출비율 추정)", "PBR (주가순자산비율 추정)"])
        show_earnings = st.checkbox("차트에 실적발표 시점 표기", value=True, key="tab3_show_earnings")
        
        st.markdown("---")
        st.markdown(f"#### 📊 현재 {target_display} 지표")
        try:
            info = yf.Ticker(target_ticker).info
            pe, ps, pb, eps = info.get('trailingPE'), info.get('priceToSalesTrailing12Months'), info.get('priceToBook'), info.get('trailingEps')
            c1, c2 = st.columns(2)
            c1.metric("Trailing PER", f"{pe:.2f}" if isinstance(pe, (int, float)) else "N/A")
            c2.metric("PSR", f"{ps:.2f}" if isinstance(ps, (int, float)) else "N/A")
            c1.metric("PBR", f"{pb:.2f}" if isinstance(pb, (int, float)) else "N/A")
            c2.metric("EPS", f"{eps:.2f}" if isinstance(eps, (int, float)) else "N/A")
        except Exception:
            st.caption("현재 지표 수집 실패")

    with col_t2:
        df_top = get_stock_data(target_ticker, top10_period, "1d")
        if df_top is not None and not df_top.empty:
            try:
                info = yf.Ticker(target_ticker).info
                eps, bps, revenue_per_share = info.get('trailingEps'), info.get('bookValue'), info.get('revenuePerShare')
                if "PER" in selected_val_metric and eps and eps > 0:
                    df_top['Valuation'] = df_top['Close'] / eps
                    val_title = "PER 추이"
                elif "PSR" in selected_val_metric and revenue_per_share and revenue_per_share > 0:
                    df_top['Valuation'] = df_top['Close'] / revenue_per_share
                    val_title = "PSR 추이"
                elif "PBR" in selected_val_metric and bps and bps > 0:
                    df_top['Valuation'] = df_top['Close'] / bps
                    val_title = "PBR 추이"
                else:
                    df_top['Valuation'] = (df_top['Close'] / df_top['Close'].iloc[0]) * 10
                    val_title = "상대 지수"
            except Exception:
                df_top['Valuation'] = df_top['Close']
                val_title = "주가 추이"

            fig_top = make_subplots(specs=[[{"secondary_y": True}]])
            fig_top.add_trace(go.Scatter(x=df_top.index, y=df_top['Close'], name="주가", line=dict(color='#2563EB', width=2)), secondary_y=False)
            fig_top.add_trace(go.Scatter(x=df_top.index, y=df_top['Valuation'], name=val_title, line=dict(color='#16A34A', width=1.5, dash='dot')), secondary_y=True)
            
            if show_earnings:
                earnings_dates = get_earnings_dates(target_ticker)
                min_date, max_date = df_top.index.min().date(), df_top.index.max().date()
                for ed in earnings_dates:
                    if min_date <= ed <= max_date + timedelta(days=15):
                        ed_str = ed.strftime('%Y-%m-%d')
                        fig_top.add_vline(x=ed_str, line_width=1.5, line_dash="dash", line_color="crimson")
                        fig_top.add_annotation(x=ed_str, y=df_top['Close'].max(), text="📢실적발표", showarrow=True, arrowhead=1, arrowcolor="crimson", ax=0, ay=-22, font=dict(size=9, color="crimson"))

            fig_top.update_layout(title=f"{target_display} ({target_ticker}) 주가 & {val_title} 및 실적발표 시점", height=530, hovermode="x unified")
            fig_top.update_yaxes(title_text="주가", secondary_y=False)
            fig_top.update_yaxes(title_text=val_title, secondary_y=True)
            st.plotly_chart(fig_top, use_container_width=True)

# =========================================================
# TAB 4: 미국 주식 전용 저평가 & 고성장 주간 추천 (자동 업데이트)
# =========================================================
with tab4:
    col_hdr1, col_hdr2 = st.columns([3, 1])
    with col_hdr1:
        st.subheader("💡 미국 시장 전용 저평가 & 고성장 추천 종목 (주간 자동 업데이트)")
        st.caption("🗓️ 본 화면의 재무 데이터 및 밸류에이션은 **1주일(7일)마다 야후 파이낸스 실시간 데이터**를 기반으로 자동 반영됩니다.")
    with col_hdr2:
        if st.button("🔄 데이터 즉시 새로고침"):
            st.cache_data.clear()
            st.rerun()

    us_recs = fetch_us_weekly_recommendations()
    
    # 요약 데이터프레임 구성
    summary_list = []
    for r in us_recs:
        summary_list.append({
            "티커 (종목명)": f"{r['ticker']} ({r['name']})",
            "섹터": r['sector'],
            "PER (Trailing / Forward)": f"{r['pe']} / {r['forward_pe']}",
            "PSR": r['ps'],
            "최근 매출 성장률": r['rev_growth'],
            "영업이익률": r['op_margin']
        })
    
    st.dataframe(pd.DataFrame(summary_list), use_container_width=True)
    
    if us_recs:
        st.caption(f"🕒 마지막 데이터 업데이트 시각: **{us_recs[0]['update_time']}**")
    
    st.markdown("---")
    st.markdown("### 🔍 미국 저평가 우량주 상세 가이드")
    
    col_u1, col_u2 = st.columns(2)
    for idx, item in enumerate(us_recs):
        target_col = col_u1 if idx % 2 == 0 else col_u2
        with target_col:
            st.markdown(f"""
            <div class="recommend-card">
                <h4>🇺🇸 {item['name']} <span style="font-size:0.9rem; color:#64748B;">({item['ticker']})</span></h4>
                <p><b>섹터:</b> {item['sector']}</p>
                <p><b>실시간 PER:</b> <span style="color:#2563EB; font-weight:bold;">{item['pe']}</span> (선행 PER: {item['forward_pe']}) | <b>PSR:</b> {item['ps']}</p>
                <p><b>매출 성장률:</b> {item['rev_growth']} | <b>영업이익률:</b> {item['op_margin']}</p>
                <hr style="margin:10px 0;">
                <p style="font-size:0.92rem; color:#334155;"><b>💡 관전 포인트:</b> {item['point']}</p>
            </div>
            """, unsafe_allow_html=True)