"""
Retirement Planning Web Application

A comprehensive retirement planning tool built with Streamlit that helps
visualize and plan for retirement with inflation-adjusted projections,
Monte Carlo simulations, tax modeling, and scenario comparison.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json
from datetime import datetime

from calculations.projections import (
    AccountBalances,
    ContributionInputs,
    RetirementInputs,
    run_projection,
    calculate_retirement_readiness,
    calculate_social_security_adjustment,
    calculate_four_percent_comparison
)
from calculations.inflation import (
    inflate_to_future,
    deflate_to_today,
    calculate_real_return
)
from calculations.montecarlo import (
    MonteCarloParams,
    run_monte_carlo_simulation,
    get_percentile_paths
)
from calculations.taxes import (
    estimate_retirement_taxes,
    project_taxes_over_retirement,
    calculate_gross_needed_for_net
)
from calculations.rmd import (
    calculate_rmd,
    project_rmds,
    check_rmd_warnings
)
from calculations.sensitivity import (
    run_sensitivity_analysis,
    create_scenario_grid,
    calculate_breakeven_scenarios
)
from calculations.scenarios import (
    ScenarioInputs,
    ScenarioResults,
    Scenario,
    ScenarioManager,
    create_comparison_table,
    suggest_scenario_variations
)
from calculations.export import (
    export_to_excel,
    format_projection_for_display,
    EXCEL_AVAILABLE
)

# Page configuration
st.set_page_config(
    page_title="Retirement Planner",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 20px;
        margin: 10px 0;
    }
    .success-high { color: #28a745; font-weight: bold; }
    .success-medium { color: #ffc107; font-weight: bold; }
    .success-low { color: #dc3545; font-weight: bold; }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
if 'scenarios' not in st.session_state:
    st.session_state.scenarios = ScenarioManager(max_scenarios=5)
if 'current_scenario_name' not in st.session_state:
    st.session_state.current_scenario_name = "Base Plan"


def format_currency(value: float) -> str:
    """Format a number as currency."""
    if abs(value) >= 1_000_000:
        return f"${value/1_000_000:.2f}M"
    elif abs(value) >= 1_000:
        return f"${value/1_000:.1f}K"
    else:
        return f"${value:,.0f}"


def format_percentage(value: float) -> str:
    """Format a decimal as percentage."""
    return f"{value*100:.1f}%"


def get_success_class(rate: float) -> str:
    """Get CSS class based on success rate."""
    if rate >= 0.90:
        return "success-high"
    elif rate >= 0.70:
        return "success-medium"
    else:
        return "success-low"


def create_portfolio_chart(df: pd.DataFrame, percentile_paths: dict = None) -> go.Figure:
    """Create the portfolio projection chart with optional Monte Carlo bands."""
    fig = go.Figure()

    # Add Monte Carlo percentile bands if available
    if percentile_paths:
        ages = list(range(df['age'].iloc[0], df['age'].iloc[0] + len(percentile_paths[50])))

        # 10th-90th percentile band
        fig.add_trace(go.Scatter(
            x=ages + ages[::-1],
            y=list(percentile_paths[90]) + list(percentile_paths[10])[::-1],
            fill='toself',
            fillcolor='rgba(31, 119, 180, 0.2)',
            line=dict(color='rgba(255,255,255,0)'),
            name='10th-90th Percentile',
            showlegend=True
        ))

        # 25th-75th percentile band
        fig.add_trace(go.Scatter(
            x=ages + ages[::-1],
            y=list(percentile_paths[75]) + list(percentile_paths[25])[::-1],
            fill='toself',
            fillcolor='rgba(31, 119, 180, 0.3)',
            line=dict(color='rgba(255,255,255,0)'),
            name='25th-75th Percentile',
            showlegend=True
        ))

        # Median line
        fig.add_trace(go.Scatter(
            x=ages,
            y=percentile_paths[50],
            mode='lines',
            name='Median (50th)',
            line=dict(color='#1f77b4', width=3)
        ))
    else:
        # Single projection line
        fig.add_trace(go.Scatter(
            x=df['age'],
            y=df['portfolio_end'],
            mode='lines',
            name='Portfolio Value',
            fill='tozeroy',
            line=dict(color='#1f77b4', width=2),
            fillcolor='rgba(31, 119, 180, 0.3)'
        ))

    # Add retirement age marker
    retirement_df = df[df['phase'] == 'retirement']
    if len(retirement_df) > 0:
        retirement_age = retirement_df.iloc[0]['age']
        fig.add_vline(
            x=retirement_age,
            line_dash="dash",
            line_color="green",
            annotation_text="Retirement",
            annotation_position="top"
        )

    fig.update_layout(
        title='Portfolio Value Projection',
        xaxis_title='Age',
        yaxis_title='Portfolio Value ($)',
        hovermode='x unified',
        showlegend=True,
        height=450,
        yaxis=dict(tickformat='$,.0f')
    )

    return fig


def create_monte_carlo_histogram(final_portfolios: np.ndarray) -> go.Figure:
    """Create histogram of final portfolio values from Monte Carlo."""
    fig = go.Figure()

    # Create histogram
    fig.add_trace(go.Histogram(
        x=final_portfolios,
        nbinsx=50,
        name='Final Portfolio Distribution',
        marker_color='#1f77b4',
        opacity=0.75
    ))

    # Add percentile lines
    p10 = np.percentile(final_portfolios, 10)
    p50 = np.percentile(final_portfolios, 50)
    p90 = np.percentile(final_portfolios, 90)

    for val, label, color in [(p10, '10th', 'red'), (p50, '50th', 'green'), (p90, '90th', 'blue')]:
        fig.add_vline(x=val, line_dash="dash", line_color=color,
                      annotation_text=f"{label}: {format_currency(val)}")

    fig.update_layout(
        title='Distribution of Final Portfolio Values',
        xaxis_title='Final Portfolio Value ($)',
        yaxis_title='Frequency',
        showlegend=False,
        height=350,
        xaxis=dict(tickformat='$,.0f')
    )

    return fig


def create_cash_flow_chart(df: pd.DataFrame) -> go.Figure:
    """Create the annual cash flow chart for retirement years."""
    retirement_df = df[df['phase'] == 'retirement'].copy()

    if len(retirement_df) == 0:
        return go.Figure()

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=retirement_df['age'],
        y=retirement_df['withdrawal_nominal'],
        name='Total Spending Need',
        marker_color='#ff7f0e'
    ))

    fig.add_trace(go.Bar(
        x=retirement_df['age'],
        y=retirement_df['social_security'],
        name='Social Security',
        marker_color='#2ca02c'
    ))

    fig.add_trace(go.Bar(
        x=retirement_df['age'],
        y=retirement_df['net_withdrawal'],
        name='From Portfolio',
        marker_color='#1f77b4'
    ))

    fig.update_layout(
        title='Annual Retirement Cash Flow',
        xaxis_title='Age',
        yaxis_title='Amount ($)',
        barmode='group',
        hovermode='x unified',
        height=400,
        yaxis=dict(tickformat='$,.0f')
    )

    return fig


def create_sensitivity_tornado(tornado_data: dict, baseline: float) -> go.Figure:
    """Create tornado chart for sensitivity analysis."""
    fig = go.Figure()

    variables = list(tornado_data.keys())
    low_values = [tornado_data[v][0] for v in variables]
    high_values = [tornado_data[v][1] for v in variables]

    # Calculate range for sorting
    ranges = [high - low for low, high in zip(low_values, high_values)]
    sorted_indices = np.argsort(ranges)[::-1]

    variables = [variables[i] for i in sorted_indices]
    low_values = [low_values[i] for i in sorted_indices]
    high_values = [high_values[i] for i in sorted_indices]

    # Low side (negative impact)
    fig.add_trace(go.Bar(
        y=variables,
        x=[low - baseline for low in low_values],
        orientation='h',
        name='Downside',
        marker_color='#dc3545'
    ))

    # High side (positive impact)
    fig.add_trace(go.Bar(
        y=variables,
        x=[high - baseline for high in high_values],
        orientation='h',
        name='Upside',
        marker_color='#28a745'
    ))

    fig.add_vline(x=0, line_color="black", line_width=2)

    fig.update_layout(
        title='Sensitivity Analysis: Impact on Success Rate',
        xaxis_title='Change in Success Rate',
        barmode='overlay',
        height=400,
        xaxis=dict(tickformat='.0%')
    )

    return fig


def create_scenario_comparison_chart(scenarios: list) -> go.Figure:
    """Create bar chart comparing multiple scenarios."""
    fig = go.Figure()

    names = [s.name for s in scenarios]
    success_rates = [s.results.success_rate if s.results else 0 for s in scenarios]
    portfolios = [s.results.portfolio_at_retirement if s.results else 0 for s in scenarios]

    fig.add_trace(go.Bar(
        x=names,
        y=[r * 100 for r in success_rates],
        name='Success Rate (%)',
        marker_color='#1f77b4',
        yaxis='y'
    ))

    fig.add_trace(go.Scatter(
        x=names,
        y=portfolios,
        name='Portfolio at Retirement',
        mode='markers+lines',
        marker=dict(size=15, color='#ff7f0e'),
        yaxis='y2'
    ))

    fig.update_layout(
        title='Scenario Comparison',
        yaxis=dict(title='Success Rate (%)', side='left'),
        yaxis2=dict(title='Portfolio at Retirement ($)', side='right',
                    overlaying='y', tickformat='$,.0f'),
        height=400,
        showlegend=True
    )

    return fig


def main():
    st.title("🎯 Retirement Planner")
    st.markdown("*Comprehensive retirement planning with Monte Carlo simulations and tax modeling*")

    # ============= SIDEBAR INPUTS =============
    with st.sidebar:
        st.header("📊 Your Information")

        # Scenario name
        scenario_name = st.text_input(
            "Scenario Name",
            value=st.session_state.current_scenario_name,
            help="Name this scenario for comparison"
        )
        st.session_state.current_scenario_name = scenario_name

        # ---------- Personal Info ----------
        with st.expander("👤 Personal Info", expanded=True):
            current_age = st.number_input(
                "Current Age", min_value=18, max_value=80, value=40,
                help="Your current age"
            )
            retirement_age = st.number_input(
                "Target Retirement Age", min_value=current_age + 1, max_value=85, value=65,
                help="The age you plan to retire"
            )
            life_expectancy = st.number_input(
                "Life Expectancy", min_value=retirement_age + 1, max_value=110, value=90,
                help="Planning horizon"
            )
            current_income = st.number_input(
                "Current Annual Income ($)", min_value=0, max_value=10_000_000,
                value=100_000, step=5_000
            )
            salary_growth = st.slider(
                "Expected Salary Growth (%/year)", min_value=0.0, max_value=10.0,
                value=3.0, step=0.5
            ) / 100
            filing_status = st.selectbox(
                "Tax Filing Status",
                options=["single", "married"],
                index=0,
                help="Used for tax calculations"
            )

        # ---------- Current Savings ----------
        with st.expander("💰 Current Savings", expanded=True):
            balance_401k = st.number_input(
                "401(k) / 403(b) Balance", min_value=0, max_value=50_000_000,
                value=150_000, step=5_000
            )
            balance_ira = st.number_input(
                "Traditional IRA Balance", min_value=0, max_value=50_000_000,
                value=25_000, step=1_000
            )
            balance_roth = st.number_input(
                "Roth IRA / Roth 401(k)", min_value=0, max_value=50_000_000,
                value=25_000, step=1_000
            )
            balance_brokerage = st.number_input(
                "Brokerage (Taxable)", min_value=0, max_value=50_000_000,
                value=0, step=1_000
            )
            balance_cash = st.number_input(
                "Cash / Savings", min_value=0, max_value=10_000_000,
                value=0, step=1_000
            )
            balance_home = st.number_input(
                "Home Equity (optional)", min_value=0, max_value=50_000_000,
                value=0, step=10_000
            )
            include_home = st.checkbox("Include home equity", value=False)
            balance_other = st.number_input(
                "Other Assets (RSUs, etc.)", min_value=0, max_value=50_000_000,
                value=0, step=5_000
            )

        # ---------- Contributions ----------
        with st.expander("📥 Annual Contributions", expanded=True):
            contrib_401k = st.number_input(
                "401(k) Contribution ($/year)", min_value=0, max_value=30_500,
                value=15_000, step=500
            )
            employer_match_pct = st.slider(
                "Employer Match (%)", min_value=0.0, max_value=10.0,
                value=4.0, step=0.5
            ) / 100
            employer_match_cap = st.number_input(
                "Employer Match Cap ($/year)", min_value=0, max_value=50_000,
                value=8_000, step=500
            )
            employer_match = min(contrib_401k * employer_match_pct, employer_match_cap)
            st.info(f"Employer match: ${employer_match:,.0f}/year")

            contrib_ira = st.number_input(
                "Traditional IRA ($/year)", min_value=0, max_value=8_000,
                value=0, step=500
            )
            contrib_roth = st.number_input(
                "Roth IRA ($/year)", min_value=0, max_value=8_000,
                value=7_000, step=500
            )
            contrib_brokerage = st.number_input(
                "Brokerage ($/year)", min_value=0, max_value=500_000,
                value=0, step=1_000
            )

        # ---------- Retirement Goals ----------
        with st.expander("🎯 Retirement Goals", expanded=True):
            st.markdown("**Target Income (Today's $)**")
            target_income_today = st.number_input(
                "Annual Spending Goal", min_value=0, max_value=1_000_000,
                value=70_000, step=5_000,
                help="Desired annual spending in today's purchasing power"
            )

            years_to_retirement = retirement_age - current_age
            future_income_yr1 = inflate_to_future(target_income_today, years_to_retirement, 0.03)
            st.caption(f"≈ ${future_income_yr1:,.0f} in Year 1 of retirement (at 3% inflation)")

            st.markdown("---")
            st.markdown("**Social Security**")
            ss_monthly = st.number_input(
                "Expected SS at 67 ($/month)", min_value=0, max_value=10_000,
                value=2_500, step=100
            )
            ss_start_age = st.select_slider(
                "SS Start Age",
                options=[62, 63, 64, 65, 66, 67, 68, 69, 70],
                value=67
            )
            ss_adjusted = calculate_social_security_adjustment(ss_monthly, ss_start_age)
            adjustment_pct = (ss_adjusted / ss_monthly - 1) * 100 if ss_monthly > 0 else 0
            if adjustment_pct >= 0:
                st.success(f"Adjusted: ${ss_adjusted:,.0f}/mo (+{adjustment_pct:.0f}%)")
            else:
                st.warning(f"Adjusted: ${ss_adjusted:,.0f}/mo ({adjustment_pct:.0f}%)")

        # ---------- Assumptions ----------
        with st.expander("⚙️ Assumptions", expanded=False):
            inflation_rate = st.slider(
                "Inflation Rate (%/year)", min_value=0.0, max_value=8.0,
                value=3.0, step=0.25
            ) / 100
            pre_retirement_return = st.slider(
                "Pre-Retirement Return (%/year)", min_value=0.0, max_value=15.0,
                value=8.0, step=0.5
            ) / 100
            post_retirement_return = st.slider(
                "Post-Retirement Return (%/year)", min_value=0.0, max_value=12.0,
                value=6.0, step=0.5
            ) / 100

            st.markdown("**Monte Carlo Settings**")
            run_monte_carlo = st.checkbox("Run Monte Carlo Simulation", value=True)
            if run_monte_carlo:
                num_simulations = st.select_slider(
                    "Number of Simulations",
                    options=[100, 500, 1000, 2500, 5000],
                    value=1000
                )
                return_std_dev = st.slider(
                    "Return Volatility (Std Dev %)", min_value=5.0, max_value=25.0,
                    value=15.0, step=1.0
                ) / 100

        # ---------- Save/Load ----------
        with st.expander("💾 Save/Load", expanded=False):
            inputs_dict = {
                "scenario_name": scenario_name,
                "current_age": current_age,
                "retirement_age": retirement_age,
                "life_expectancy": life_expectancy,
                "current_income": current_income,
                "salary_growth": salary_growth,
                "filing_status": filing_status,
                "balances": {
                    "401k": balance_401k, "ira": balance_ira, "roth": balance_roth,
                    "brokerage": balance_brokerage, "cash": balance_cash,
                    "home": balance_home, "other": balance_other
                },
                "include_home": include_home,
                "contributions": {
                    "401k": contrib_401k, "employer_match_pct": employer_match_pct,
                    "employer_match_cap": employer_match_cap, "ira": contrib_ira,
                    "roth": contrib_roth, "brokerage": contrib_brokerage
                },
                "target_income_today": target_income_today,
                "ss_monthly": ss_monthly,
                "ss_start_age": ss_start_age,
                "inflation_rate": inflation_rate,
                "pre_retirement_return": pre_retirement_return,
                "post_retirement_return": post_retirement_return
            }

            st.download_button(
                "📥 Download Inputs (JSON)",
                data=json.dumps(inputs_dict, indent=2),
                file_name=f"retirement_plan_{scenario_name.replace(' ', '_')}.json",
                mime="application/json"
            )

    # ============= BUILD INPUTS =============
    balances = AccountBalances(
        traditional_401k=balance_401k,
        traditional_ira=balance_ira,
        roth_ira=balance_roth,
        roth_401k=0,
        brokerage=balance_brokerage,
        cash_savings=balance_cash,
        home_equity=balance_home,
        other_assets=balance_other
    )

    contributions = ContributionInputs(
        contribution_401k=contrib_401k,
        employer_match=employer_match,
        contribution_ira=contrib_ira,
        contribution_roth=contrib_roth,
        contribution_brokerage=contrib_brokerage,
        contribution_cash=0
    )

    inputs = RetirementInputs(
        current_age=current_age,
        retirement_age=retirement_age,
        life_expectancy=life_expectancy,
        current_income=current_income,
        salary_growth_rate=salary_growth,
        balances=balances,
        contributions=contributions,
        target_income_today=target_income_today,
        social_security_monthly=ss_monthly,
        social_security_start_age=ss_start_age,
        inflation_rate=inflation_rate,
        pre_retirement_return=pre_retirement_return,
        post_retirement_return=post_retirement_return,
        include_home_equity=include_home
    )

    # ============= RUN CALCULATIONS =============
    projection_df = run_projection(inputs)
    readiness = calculate_retirement_readiness(projection_df, target_income_today)

    # Monte Carlo
    mc_results = None
    percentile_paths = None
    total_savings = balances.total if include_home else (balances.total - balances.home_equity)
    annual_contributions = contrib_401k + employer_match + contrib_ira + contrib_roth + contrib_brokerage

    if run_monte_carlo:
        mc_params = MonteCarloParams(
            num_simulations=num_simulations,
            mean_return_pre=pre_retirement_return,
            std_dev_pre=return_std_dev,
            mean_return_post=post_retirement_return,
            std_dev_post=return_std_dev * 0.7,  # Less volatile in retirement
            mean_inflation=inflation_rate
        )

        mc_results = run_monte_carlo_simulation(
            starting_portfolio=total_savings,
            years_to_retirement=years_to_retirement,
            years_in_retirement=life_expectancy - retirement_age,
            annual_contribution=annual_contributions,
            target_income_today=target_income_today,
            social_security_annual=ss_adjusted * 12,
            ss_start_year=max(0, ss_start_age - retirement_age),
            params=mc_params,
            seed=42
        )

        percentile_paths = get_percentile_paths(mc_results.portfolio_paths)

    # ============= MAIN CONTENT =============

    # Create tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Overview", "🎲 Monte Carlo", "💰 Taxes & RMDs",
        "📈 Sensitivity", "🔄 Scenarios"
    ])

    # ========== TAB 1: OVERVIEW ==========
    with tab1:
        # Summary metrics
        st.subheader("📊 Summary")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Years to Retirement", f"{years_to_retirement}")

        with col2:
            st.metric("Current Savings", format_currency(total_savings))

        with col3:
            st.metric("Portfolio at Retirement", format_currency(readiness['portfolio_at_retirement']))

        with col4:
            if mc_results:
                st.metric(
                    "Success Probability",
                    f"{mc_results.success_rate*100:.0f}%",
                    delta="Monte Carlo" if mc_results.success_rate >= 0.9 else None
                )
            else:
                st.metric(
                    "Money Lasts?",
                    "✅ YES" if readiness['money_lasts'] else "❌ NO"
                )

        col5, col6, col7, col8 = st.columns(4)

        with col5:
            st.metric("Annual Savings", format_currency(annual_contributions))

        with col6:
            st.metric("Target (Today's $)", format_currency(target_income_today))

        with col7:
            st.metric("Withdrawal Rate", format_percentage(readiness['implied_withdrawal_rate']))

        with col8:
            st.metric("SS Income/Year", format_currency(ss_adjusted * 12))

        # Inflation explainer
        with st.expander("💡 Understanding Your Target Income", expanded=False):
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"""
                **Your target: ${target_income_today:,.0f}/year in today's dollars**

                This means maintaining ${target_income_today:,.0f} in purchasing power throughout retirement.
                """)
            with col_b:
                st.markdown(f"""
                **Actual withdrawals (nominal $):**
                - Age {retirement_age}: **${inflate_to_future(target_income_today, years_to_retirement, inflation_rate):,.0f}**
                - Age 75: **${inflate_to_future(target_income_today, 75 - current_age, inflation_rate):,.0f}**
                - Age 85: **${inflate_to_future(target_income_today, 85 - current_age, inflation_rate):,.0f}**
                """)

        # Portfolio chart
        st.markdown("---")
        fig_portfolio = create_portfolio_chart(projection_df, percentile_paths)
        st.plotly_chart(fig_portfolio, use_container_width=True)

        # Cash flow chart
        st.markdown("### Retirement Cash Flow")
        fig_cashflow = create_cash_flow_chart(projection_df)
        st.plotly_chart(fig_cashflow, use_container_width=True)

        # Year-by-year table
        st.markdown("---")
        st.subheader("📋 Year-by-Year Breakdown")

        display_df = format_projection_for_display(projection_df)

        # Export buttons
        col_exp1, col_exp2, col_exp3 = st.columns([1, 1, 4])

        with col_exp1:
            csv = projection_df.to_csv(index=False)
            st.download_button(
                "📥 CSV",
                data=csv,
                file_name="retirement_projection.csv",
                mime="text/csv"
            )

        with col_exp2:
            if EXCEL_AVAILABLE:
                summary_metrics = {
                    'years_to_retirement': years_to_retirement,
                    'current_savings': total_savings,
                    'portfolio_at_retirement': readiness['portfolio_at_retirement'],
                    'final_portfolio': readiness['final_portfolio'],
                    'success_rate': mc_results.success_rate if mc_results else (1.0 if readiness['money_lasts'] else 0.0),
                    'implied_withdrawal_rate': readiness['implied_withdrawal_rate'],
                    'target_income_today': target_income_today,
                    'social_security_annual': ss_adjusted * 12
                }

                mc_export = None
                if mc_results:
                    mc_export = {
                        'success_rate': mc_results.success_rate,
                        'num_simulations': num_simulations,
                        'median_final': mc_results.median_final_portfolio,
                        'percentile_10': mc_results.percentile_10_final,
                        'percentile_90': mc_results.percentile_90_final
                    }

                excel_buffer = export_to_excel(
                    projection_df=projection_df,
                    inputs=inputs_dict,
                    summary_metrics=summary_metrics,
                    monte_carlo_results=mc_export
                )

                st.download_button(
                    "📥 Excel",
                    data=excel_buffer,
                    file_name=f"retirement_plan_{scenario_name.replace(' ', '_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

        st.dataframe(display_df, use_container_width=True, height=400)

    # ========== TAB 2: MONTE CARLO ==========
    with tab2:
        st.subheader("🎲 Monte Carlo Simulation")

        if not run_monte_carlo:
            st.info("Enable Monte Carlo simulation in the sidebar under 'Assumptions'")
        else:
            # Big success rate display
            col_mc1, col_mc2, col_mc3 = st.columns([2, 1, 1])

            with col_mc1:
                success_pct = mc_results.success_rate * 100
                if success_pct >= 90:
                    st.success(f"### ✅ {success_pct:.0f}% Success Rate")
                elif success_pct >= 70:
                    st.warning(f"### ⚠️ {success_pct:.0f}% Success Rate")
                else:
                    st.error(f"### ❌ {success_pct:.0f}% Success Rate")

                st.caption(f"Based on {num_simulations:,} simulations")

            with col_mc2:
                st.metric("Median Final Portfolio", format_currency(mc_results.median_final_portfolio))

            with col_mc3:
                st.metric("10th Percentile", format_currency(mc_results.percentile_10_final))

            # Histogram
            st.markdown("### Distribution of Outcomes")
            fig_hist = create_monte_carlo_histogram(mc_results.final_portfolios)
            st.plotly_chart(fig_hist, use_container_width=True)

            # Percentile paths chart
            st.markdown("### Probability Bands")
            fig_bands = create_portfolio_chart(projection_df, percentile_paths)
            fig_bands.update_layout(title="Portfolio Value with Probability Bands")
            st.plotly_chart(fig_bands, use_container_width=True)

            # Interpretation
            with st.expander("📖 How to Interpret These Results"):
                st.markdown(f"""
                **Success Rate ({mc_results.success_rate*100:.0f}%)**: In {int(mc_results.success_rate * num_simulations):,}
                out of {num_simulations:,} simulations, your money lasted through age {life_expectancy}.

                **What the bands show:**
                - **10th-90th percentile**: 80% of outcomes fall within this range
                - **25th-75th percentile**: 50% of outcomes fall within this narrower range
                - **Median (50th)**: The "typical" outcome

                **Why it matters:**
                A single projection (like the 4% rule) assumes constant returns. In reality, returns vary
                year to year. Monte Carlo captures this uncertainty by running many simulations with
                different random returns.

                **Rules of thumb:**
                - 90%+ success rate: Generally considered safe
                - 80-90%: Acceptable with flexibility to adjust spending
                - Below 80%: Consider adjustments (save more, work longer, or spend less)
                """)

    # ========== TAB 3: TAXES & RMDs ==========
    with tab3:
        st.subheader("💰 Tax Projections & RMDs")

        # Tax estimate for first year of retirement
        st.markdown("### First Year of Retirement Tax Estimate")

        first_year_withdrawal = inflate_to_future(target_income_today, years_to_retirement, inflation_rate)
        ss_income = ss_adjusted * 12

        # Simple allocation assumption: draw from traditional first
        net_needed = max(0, first_year_withdrawal - ss_income)

        tax_estimate = estimate_retirement_taxes(
            traditional_withdrawal=net_needed,
            roth_withdrawal=0,
            taxable_withdrawal=0,
            social_security=ss_income,
            filing_status=filing_status,
            age=retirement_age
        )

        col_tax1, col_tax2, col_tax3, col_tax4 = st.columns(4)

        with col_tax1:
            st.metric("Gross Income Needed", format_currency(first_year_withdrawal))

        with col_tax2:
            st.metric("Federal Tax", format_currency(tax_estimate.federal_tax))

        with col_tax3:
            st.metric("Effective Tax Rate", format_percentage(tax_estimate.effective_rate))

        with col_tax4:
            st.metric("After-Tax Income", format_currency(tax_estimate.after_tax_income))

        # RMD Analysis
        st.markdown("---")
        st.markdown("### Required Minimum Distributions (RMDs)")

        traditional_at_retirement = readiness['portfolio_at_retirement'] * 0.7  # Estimate

        rmd_warnings = check_rmd_warnings(
            traditional_balance_at_retirement=traditional_at_retirement,
            retirement_age=retirement_age,
            life_expectancy=life_expectancy,
            target_income_today=target_income_today,
            inflation_rate=inflation_rate,
            annual_return=post_retirement_return
        )

        if rmd_warnings:
            st.warning(f"⚠️ Found {len(rmd_warnings)} year(s) where RMDs exceed your target spending")
            for warning in rmd_warnings[:3]:  # Show first 3
                st.markdown(f"- **Age {warning.age}**: RMD of {format_currency(warning.rmd_amount)} "
                           f"exceeds target by {format_currency(warning.excess_amount)}")
        else:
            st.success("✅ No RMD issues detected - your withdrawals should cover RMD requirements")

        # RMD projection table
        st.markdown("### Projected RMDs by Age")

        rmd_projections = project_rmds(
            starting_balance=traditional_at_retirement,
            starting_age=retirement_age,
            ending_age=min(life_expectancy, 95),
            annual_return=post_retirement_return
        )

        rmd_data = []
        for rmd in rmd_projections:
            if rmd.is_rmd_required:
                rmd_data.append({
                    'Age': rmd.age,
                    'Account Balance': f"${rmd.account_balance:,.0f}",
                    'Distribution Period': f"{rmd.distribution_period:.1f}",
                    'RMD Amount': f"${rmd.rmd_amount:,.0f}"
                })

        if rmd_data:
            st.dataframe(pd.DataFrame(rmd_data), use_container_width=True, height=300)

        # Tax optimization tips
        with st.expander("💡 Tax Optimization Strategies"):
            st.markdown("""
            **Withdrawal Order Strategy:**
            1. **Taxable accounts first** - Capital gains rates are often lower
            2. **Tax-deferred accounts second** - Ordinary income tax rates
            3. **Roth accounts last** - Tax-free growth maximizes benefit

            **Roth Conversion Ladder:**
            Consider converting some traditional IRA to Roth each year before retirement,
            staying within lower tax brackets. This reduces future RMDs.

            **Social Security Timing:**
            Delaying SS to 70 increases benefits 8%/year and gives more years to do
            Roth conversions in lower brackets.
            """)

    # ========== TAB 4: SENSITIVITY ANALYSIS ==========
    with tab4:
        st.subheader("📈 Sensitivity Analysis")

        if not run_monte_carlo:
            st.info("Enable Monte Carlo simulation for sensitivity analysis")
        else:
            with st.spinner("Running sensitivity analysis..."):
                sensitivity = run_sensitivity_analysis(
                    starting_portfolio=total_savings,
                    years_to_retirement=years_to_retirement,
                    years_in_retirement=life_expectancy - retirement_age,
                    annual_contribution=annual_contributions,
                    target_income_today=target_income_today,
                    social_security_annual=ss_adjusted * 12,
                    num_simulations=min(500, num_simulations)
                )

            # Tornado chart
            st.markdown("### Impact of Key Variables")
            fig_tornado = create_sensitivity_tornado(
                sensitivity.tornado_data,
                sensitivity.baseline_success_rate
            )
            st.plotly_chart(fig_tornado, use_container_width=True)

            st.info(f"**Most sensitive variable:** {sensitivity.most_sensitive_variable}")

            # Sensitivity matrix
            st.markdown("### Detailed Results")
            st.dataframe(sensitivity.sensitivity_matrix, use_container_width=True)

            # Breakeven analysis
            st.markdown("---")
            st.markdown("### What Would It Take to Reach 90% Success?")

            if mc_results.success_rate >= 0.90:
                st.success("✅ You're already at or above 90% success rate!")
            else:
                breakeven = calculate_breakeven_scenarios(
                    starting_portfolio=total_savings,
                    years_to_retirement=years_to_retirement,
                    years_in_retirement=life_expectancy - retirement_age,
                    annual_contribution=annual_contributions,
                    target_income_today=target_income_today,
                    social_security_annual=ss_adjusted * 12,
                    target_success_rate=0.90,
                    num_simulations=300
                )

                col_be1, col_be2, col_be3 = st.columns(3)

                with col_be1:
                    if 'spending_reduction' in breakeven:
                        sr = breakeven['spending_reduction']
                        st.metric(
                            "Reduce Spending By",
                            f"{(1-sr['multiplier'])*100:.0f}%",
                            delta=f"→ ${sr['new_target']:,.0f}/year"
                        )

                with col_be2:
                    if 'extra_working_years' in breakeven:
                        st.metric(
                            "Work Longer",
                            f"+{breakeven['extra_working_years']} years",
                            delta=f"Retire at {retirement_age + breakeven['extra_working_years']}"
                        )

                with col_be3:
                    if 'savings_increase' in breakeven:
                        si = breakeven['savings_increase']
                        st.metric(
                            "Increase Savings By",
                            f"{(si['multiplier']-1)*100:.0f}%",
                            delta=f"+${si['additional_amount']:,.0f}/year"
                        )

    # ========== TAB 5: SCENARIOS ==========
    with tab5:
        st.subheader("🔄 Scenario Comparison")

        # Save current scenario
        col_save1, col_save2 = st.columns([3, 1])

        with col_save1:
            st.markdown(f"**Current scenario:** {scenario_name}")

        with col_save2:
            if st.button("💾 Save Scenario"):
                scenario_inputs = ScenarioInputs(
                    current_age=current_age,
                    retirement_age=retirement_age,
                    life_expectancy=life_expectancy,
                    current_income=current_income,
                    salary_growth_rate=salary_growth,
                    balance_401k=balance_401k,
                    balance_ira=balance_ira,
                    balance_roth=balance_roth,
                    balance_brokerage=balance_brokerage,
                    balance_cash=balance_cash,
                    balance_home=balance_home,
                    balance_other=balance_other,
                    include_home=include_home,
                    contrib_401k=contrib_401k,
                    employer_match_pct=employer_match_pct,
                    employer_match_cap=employer_match_cap,
                    contrib_ira=contrib_ira,
                    contrib_roth=contrib_roth,
                    contrib_brokerage=contrib_brokerage,
                    target_income_today=target_income_today,
                    ss_monthly=ss_monthly,
                    ss_start_age=ss_start_age,
                    inflation_rate=inflation_rate,
                    pre_retirement_return=pre_retirement_return,
                    post_retirement_return=post_retirement_return,
                    filing_status=filing_status
                )

                scenario_results = ScenarioResults(
                    portfolio_at_retirement=readiness['portfolio_at_retirement'],
                    final_portfolio=readiness['final_portfolio'],
                    success_rate=mc_results.success_rate if mc_results else (1.0 if readiness['money_lasts'] else 0.0),
                    money_lasts=readiness['money_lasts'],
                    implied_withdrawal_rate=readiness['implied_withdrawal_rate']
                )

                scenario = Scenario(
                    name=scenario_name,
                    inputs=scenario_inputs,
                    results=scenario_results
                )

                st.session_state.scenarios.add_scenario(scenario)
                st.success(f"Saved scenario: {scenario_name}")

        # List saved scenarios
        st.markdown("---")
        st.markdown("### Saved Scenarios")

        saved_names = st.session_state.scenarios.list_scenarios()
        if not saved_names:
            st.info("No scenarios saved yet. Save your current scenario above to compare different plans.")
        else:
            scenarios_to_compare = []
            for name in saved_names:
                scenario = st.session_state.scenarios.get_scenario(name)
                if scenario:
                    scenarios_to_compare.append(scenario)

            if len(scenarios_to_compare) >= 1:
                # Comparison chart
                if len(scenarios_to_compare) >= 2:
                    fig_compare = create_scenario_comparison_chart(scenarios_to_compare)
                    st.plotly_chart(fig_compare, use_container_width=True)

                # Comparison table
                comparison_data = create_comparison_table(scenarios_to_compare)
                st.dataframe(pd.DataFrame(comparison_data), use_container_width=True)

                # Delete scenario
                st.markdown("---")
                delete_name = st.selectbox("Remove scenario:", options=[""] + saved_names)
                if delete_name and st.button("🗑️ Remove"):
                    st.session_state.scenarios.remove_scenario(delete_name)
                    st.rerun()

        # Suggested variations
        st.markdown("---")
        with st.expander("💡 Suggested Scenarios to Try"):
            current_scenario = Scenario(
                name="Current",
                inputs=ScenarioInputs(
                    current_age=current_age,
                    retirement_age=retirement_age,
                    life_expectancy=life_expectancy,
                    target_income_today=target_income_today,
                    contrib_401k=contrib_401k,
                    contrib_brokerage=contrib_brokerage,
                    pre_retirement_return=pre_retirement_return,
                    post_retirement_return=post_retirement_return,
                    ss_start_age=ss_start_age
                )
            )

            suggestions = suggest_scenario_variations(current_scenario)
            for sug in suggestions:
                st.markdown(f"**{sug['name']}**: {sug['description']}")

    # ============= FOOTER =============
    st.markdown("---")
    st.caption("""
    **Disclaimer:** This tool is for educational purposes only and does not constitute financial advice.
    Consult with a qualified financial advisor before making retirement decisions.
    Past performance does not guarantee future results. Tax calculations are estimates only.
    """)


if __name__ == "__main__":
    main()
