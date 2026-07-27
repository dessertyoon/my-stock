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
    .metric-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 15px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">📈 MyStock 통합 분석 대시보드</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">개별 종목 기술적 분석, 거시경제 지표 및 고점 종목 밸류에이션 / 실적발표 모니터링</div>', unsafe_allow_html=True)

# ---------------------------------------------------------
# 데이터 캐싱 함수
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_stock_data(ticker, period, interval):
    """주식 가격 데이터 가져오기"""
    try:
        data = yf.Ticker(ticker).history(period=period, interval=interval)
        if data.empty:
            return None
        return data
    except Exception:
        return None

@st.cache_data(ttl=3600)
def get_macro_data(period='2y'):
    """거시경제 지표 데이터 가져오기 (S&P 500 포함)"""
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
                df_dict[name] = hist['Close']
        except Exception:
            pass
    df = pd.DataFrame(df_dict).dropna(how='all').ffill()
    return df

@st.cache_data(ttl=3600)
def get_earnings_dates(ticker):
    """종목의 최근 및 향후 실적발표 시점 가져오기"""
    try:
        t = yf.Ticker(ticker)
        dates = t.earnings_dates
        if dates is not None and not dates.empty:
            # 타임존 제거 및 리스트 변환
            dates_list = dates.index.tz_localize(None).to_pydatetime()
            return dates_list
    except Exception:
        pass
    return []

# TOP 10 관심 종목 리스트 (주가 고점 근처 대표 종목)
TOP10_TICKERS = {
    "엔비디아 (NVDA)": "NVDA",
    "애플 (AAPL)": "AAPL",
    "마이크로소프트 (MSFT)": "MSFT",
    "아마존 (AMZN)": "AMZN",
    "알파벳 (GOOGL)": "GOOGL",
    "메타 (META)": "META",
    "브로드컴 (AVGO)": "AVGO",
    "일라이릴리 (LLY)": "LLY",
    "테슬라 (TSLA)": "TSLA",
    "코스트코 (COST)": "COST"
}

# ---------------------------------------------------------
# 탭 구성
# ---------------------------------------------------------
tab1, tab2, tab3 = st.tabs([
    "📊 1. 기본 차트 (일봉/주봉/월봉)", 
    "🌐 2. 거시경제 상세 차트 (S&P 500 포함)", 
    "🏆 3. 최근 고점 TOP 10 밸류에이션 & 실적발표"
])

# =========================================================
# TAB 1: 기본 차트 (일/주/월 선택 기능 반영)
# =========================================================
with tab1:
    st.subheader("📌 개별 종목 주가 차트")
    
    col_input1, col_input2, col_input3 = st.columns([2, 1, 1])
    
    with col_input1:
        symbol = st.text_input("티커(Ticker) 입력", value="NVDA", help="예: NVDA, AAPL, TSLA, 005930.KS(삼성전자)").upper()
    
    with col_input2:
        # [반영사항 1] 일봉 / 주봉 / 월봉 선택 옵션
        timeframe = st.selectbox(
            "주기 선택 (봉 차트)", 
            options=["일봉 (Daily)", "주봉 (Weekly)", "월봉 (Monthly)"],
            index=0
        )
    
    with col_input3:
        # 주기에 따른 조회 기간 매핑
        period_options = {
            "일봉 (Daily)": ["3mo", "6mo", "1y", "2y", "5y"],
            "주봉 (Weekly)": ["1y", "2y", "5y", "10y", "max"],
            "월봉 (Monthly)": ["2y", "5y", "10y", "max"]
        }
        selected_period = st.selectbox("조회 기간", options=period_options[timeframe], index=2)
    
    # yfinance 인터벌 매핑
    interval_map = {
        "일봉 (Daily)": "1d",
        "주봉 (Weekly)": "1wk",
        "월봉 (Monthly)": "1mo"
    }
    
    df_stock = get_stock_data(symbol, selected_period, interval_map[timeframe])
    
    if df_stock is not None and not df_stock.empty:
        # 이동평균선 계산
        df_stock['MA20'] = df_stock['Close'].rolling(window=20).mean()
        df_stock['MA60'] = df_stock['Close'].rolling(window=60).mean()
        
        # Plotly 서브플롯 (캔들스틱 + 거래량)
        fig = make_subplots(
            rows=2, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.05, 
            row_heights=[0.75, 0.25],
            subplot_titles=(f"{symbol} {timeframe} 주가 추이", "거래량")
        )
        
        # 캔들스틱 차트
        fig.add_trace(go.Candlestick(
            x=df_stock.index,
            open=df_stock['Open'],
            high=df_stock['High'],
            low=df_stock['Low'],
            close=df_stock['Close'],
            name="OHLC"
        ), row=1, col=1)
        
        # 이동평균선
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA20'], mode='lines', name='20선', line=dict(color='orange', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['MA60'], mode='lines', name='60선', line=dict(color='purple', width=1.5)), row=1, col=1)
        
        # 거래량 차트
        colors = ['red' if row['Open'] - row['Close'] >= 0 else 'green' for _, row in df_stock.iterrows()]
        fig.add_trace(go.Bar(
            x=df_stock.index,
            y=df_stock['Volume'],
            name="Volume",
            marker_color=colors,
            showlegend=False
        ), row=2, col=1)
        
        fig.update_layout(
            height=580,
            xaxis_rangeslider_visible=False,
            margin=dict(l=20, r=20, t=40, b=20),
            hovermode="x unified"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.error(f"'{symbol}' 종목 데이터를 불러올 수 없습니다. 티커명을 확인해 주세요.")

# =========================================================
# TAB 2: 거시경제 상세 차트 (S&P 500 그래프 추가 반영)
# =========================================================
with tab2:
    st.subheader("🌐 주요 거시경제 지표 & S&P 500 비교 분석")
    st.info("💡 **S&P 500** 지수와 주요 거시경제 지표(국채금리, 환율, 원유, 금, VIX)를 통합 또는 개별 비교 분석합니다.")
    
    macro_period = st.select_slider(
        "거시경제 데이터 기간 선택",
        options=["6mo", "1y", "2y", "5y", "10y"],
        value="2y"
    )
    
    df_macro = get_macro_data(period=macro_period)
    
    if not df_macro.empty:
        col_m1, col_m2 = st.columns([1, 2])
        
        with col_m1:
            chart_type = st.radio("차트 모드 선택", ["상대 수익률 추이 (기준점=100)", "지표별 이중 축 비교"])
            
            selected_indicators = st.multiselect(
                "비교할 지표 선택",
                options=list(df_macro.columns),
                default=["S&P 500", "미국 10년물 국채금리", "원/달러 환율"]
            )
        
        with col_m2:
            if selected_indicators:
                fig_macro = go.Figure()
                
                if chart_type == "상대 수익률 추이 (기준점=100)":
                    # 첫 번째 유효값을 100으로 정규화
                    for col in selected_indicators:
                        norm_series = (df_macro[col] / df_macro[col].iloc[0]) * 100
                        # S&P 500 강조 표시
                        width = 3 if col == "S&P 500" else 1.5
                        fig_macro.add_trace(go.Scatter(
                            x=df_macro.index, 
                            y=norm_series, 
                            mode='lines', 
                            name=col,
                            line=dict(width=width)
                        ))
                    fig_macro.update_layout(
                        title="지표별 상대 변동 추이 (시작일 = 100)",
                        yaxis_title="정규화 지수",
                        height=500,
                        hovermode="x unified"
                    )
                else:
                    # 이중 축 차트 (S&P 500 vs 선택 지표 1개)
                    primary_target = "S&P 500"
                    secondary_target = [c for c in selected_indicators if c != primary_target]
                    
                    fig_macro = make_subplots(specs=[[{"secondary_y": True}]])
                    
                    # 좌측 축: S&P 500
                    fig_macro.add_trace(
                        go.Scatter(x=df_macro.index, y=df_macro[primary_target], name=primary_target, line=dict(color='blue', width=2.5)),
                        secondary_y=False
                    )
                    
                    # 우측 축: 나머지 지표들
                    colors = ['red', 'green', 'orange', 'purple', 'brown']
                    for idx, sec in enumerate(secondary_target):
                        fig_macro.add_trace(
                            go.Scatter(x=df_macro.index, y=df_macro[sec], name=sec, line=dict(color=colors[idx % len(colors)], dash='dash')),
                            secondary_y=True
                        )
                    
                    fig_macro.update_layout(
                        title=f"S&P 500 (좌) vs 선택 지표 (우) 비교 차트",
                        height=500,
                        hovermode="x unified"
                    )
                    fig_macro.update_yaxes(title_text="S&P 500 지수", secondary_y=False)
                    fig_macro.update_yaxes(title_text="기타 지표 값", secondary_y=True)
                
                st.plotly_chart(fig_macro, use_container_width=True)
            else:
                st.warning("하나 이상의 지표를 선택해 주세요.")
    else:
        st.error("거시경제 데이터를 불러오는 데 실패했습니다.")

# =========================================================
# TAB 3: 최근 고점 TOP 10 밸류에이션 & 실적발표 시점 표시
# =========================================================
with tab3:
    st.subheader("🏆 최근 주가 고점 TOP 10 기업 밸류에이션 & 실적발표 분석")
    st.info("💡 종목별 주가 추이와 함께 **기업 실적발표 시점(수직 점선)**을 차트에 시각적으로 표시합니다.")
    
    col_t1, col_t2 = st.columns([1, 2])
    
    with col_t1:
        selected_top10_label = st.selectbox("분석 대상 TOP 10 종목 선택", list(TOP10_TICKERS.keys()))
        selected_top10_ticker = TOP10_TICKERS[selected_top10_label]
        
        top10_period = st.selectbox("조회 기간 선택", ["6mo", "1y", "2y"], index=1)
        
        # 실적 발표 옵션
        show_earnings = st.checkbox("차트에 실적발표 시점 표시", value=True)
        
        # 밸류에이션 지표 간이 조회
        st.markdown("---")
        st.markdown(f"#### 📊 {selected_top10_label} 요약 지표")
        try:
            info = yf.Ticker(selected_top10_ticker).info
            pe = info.get('trailingPE', 'N/A')
            forward_pe = info.get('forwardPE', 'N/A')
            ps = info.get('priceToSalesTrailing12Months', 'N/A')
            pb = info.get('priceToBook', 'N/A')
            
            col_met1, col_met2 = st.columns(2)
            col_met1.metric("Trailing PER", f"{pe:.2f}" if isinstance(pe, (int, float)) else pe)
            col_met2.metric("Forward PER", f"{forward_pe:.2f}" if isinstance(forward_pe, (int, float)) else forward_pe)
            col_met1.metric("PSR", f"{ps:.2f}" if isinstance(ps, (int, float)) else ps)
            col_met2.metric("PBR", f"{pb:.2f}" if isinstance(pb, (int, float)) else pb)
        except Exception:
            st.caption("기초 밸류에이션 데이터 가져오기 실패")

    with col_t2:
        df_top = get_stock_data(selected_top10_ticker, top10_period, "1d")
        
        if df_top is not None and not df_top.empty:
            fig_top = go.Figure()
            
            # 주가 선 차트
            fig_top.add_trace(go.Scatter(
                x=df_top.index,
                y=df_top['Close'],
                mode='lines',
                name=f"{selected_top10_ticker} 종가",
                line=dict(color='#2563EB', width=2)
            ))
            
            # [반영사항 3] 기업 실적발표 시점 차트 표시
            if show_earnings:
                earnings_dates = get_earnings_dates(selected_top10_ticker)
                
                min_date = df_top.index.min().to_pydatetime().replace(tzinfo=None) if hasattr(df_top.index.min(), 'to_pydatetime') else df_top.index.min()
                max_date = df_top.index.max().to_pydatetime().replace(tzinfo=None) if hasattr(df_top.index.max(), 'to_pydatetime') else df_top.index.max()
                
                count = 0
                for ed in earnings_dates:
                    ed_naive = ed.replace(tzinfo=None) if hasattr(ed, 'replace') else ed
                    # 조회 기간 내에 존재하는 실적발표일만 표시
                    if min_date <= ed_naive <= max_date + timedelta(days=30):
                        fig_top.add_vline(
                            x=ed_naive,
                            line_width=1.5,
                            line_dash="dash",
                            line_color="crimson"
                        )
                        fig_top.add_annotation(
                            x=ed_naive,
                            y=df_top['Close'].max() * 0.98,
                            text="📢 실적발표",
                            showarrow=True,
                            arrowhead=1,
                            arrowcolor="crimson",
                            ax=0,
                            ay=-25,
                            font=dict(size=10, color="crimson")
                        )
                        count += 1
                
                if count > 0:
                    st.caption(f"📌 차트에 {count}개의 실적발표 시점(붉은 점선)이 표시되었습니다.")
                else:
                    st.caption("ℹ️ 해당 기간 내에 확인된 실적발표 기록이 없습니다.")

            fig_top.update_layout(
                title=f"{selected_top10_label} 주가 추이 및 실적발표 이벤트 시점",
                xaxis_title="날짜",
                yaxis_title="주가 ($)",
                height=520,
                hovermode="x unified"
            )
            
            st.plotly_chart(fig_top, use_container_width=True)
        else:
            st.error("종목 데이터를 가져올 수 없습니다.")
```eof