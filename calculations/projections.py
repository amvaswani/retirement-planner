"""
Portfolio projection calculations for retirement planning.

This module handles projecting portfolio growth during accumulation phase
and drawdown during retirement phase.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from .inflation import inflate_to_future, deflate_to_today


@dataclass
class AccountBalances:
    """Current balances by account type."""
    traditional_401k: float = 0.0
    traditional_ira: float = 0.0
    roth_ira: float = 0.0
    roth_401k: float = 0.0
    brokerage: float = 0.0
    cash_savings: float = 0.0
    home_equity: float = 0.0
    other_assets: float = 0.0

    @property
    def total(self) -> float:
        """Total of all accounts."""
        return (
            self.traditional_401k +
            self.traditional_ira +
            self.roth_ira +
            self.roth_401k +
            self.brokerage +
            self.cash_savings +
            self.home_equity +
            self.other_assets
        )

    @property
    def investable(self) -> float:
        """Total investable assets (excludes home equity and cash)."""
        return (
            self.traditional_401k +
            self.traditional_ira +
            self.roth_ira +
            self.roth_401k +
            self.brokerage +
            self.other_assets
        )


@dataclass
class ContributionInputs:
    """Annual contribution amounts by account type."""
    contribution_401k: float = 0.0
    employer_match: float = 0.0  # Calculated based on match % and cap
    contribution_ira: float = 0.0
    contribution_roth: float = 0.0
    contribution_brokerage: float = 0.0
    contribution_cash: float = 0.0


@dataclass
class RetirementInputs:
    """All inputs needed for retirement projection."""
    current_age: int
    retirement_age: int
    life_expectancy: int
    current_income: float
    salary_growth_rate: float
    balances: AccountBalances
    contributions: ContributionInputs
    target_income_today: float  # Desired retirement income in today's dollars
    social_security_monthly: float
    social_security_start_age: int
    inflation_rate: float
    pre_retirement_return: float
    post_retirement_return: float
    include_home_equity: bool = False


def calculate_social_security_adjustment(
    base_amount: float,
    start_age: int
) -> float:
    """
    Adjust Social Security benefit based on claiming age.

    Full retirement age (FRA) is 67 for those born 1960+.
    - Claiming at 62: ~70% of FRA benefit (30% reduction)
    - Claiming at 67: 100% of FRA benefit
    - Claiming at 70: ~124% of FRA benefit (8% per year delayed)

    Args:
        base_amount: Monthly benefit at full retirement age (67)
        start_age: Age at which benefits will be claimed

    Returns:
        Adjusted monthly benefit amount
    """
    if start_age < 62:
        start_age = 62
    elif start_age > 70:
        start_age = 70

    if start_age == 67:
        return base_amount
    elif start_age < 67:
        # Reduction for early claiming: ~6.67% per year for first 3 years,
        # ~5% per year for years 4-5
        years_early = 67 - start_age
        if years_early <= 3:
            reduction = years_early * 0.0667
        else:
            reduction = 0.20 + (years_early - 3) * 0.05
        return base_amount * (1 - reduction)
    else:
        # Increase for delayed claiming: 8% per year after FRA
        years_delayed = start_age - 67
        increase = years_delayed * 0.08
        return base_amount * (1 + increase)


def project_single_year(
    portfolio_start: float,
    contribution: float,
    withdrawal: float,
    return_rate: float
) -> Tuple[float, float]:
    """
    Project portfolio value for a single year.

    Assumes:
    - Contributions made at start of year
    - Withdrawals made at start of year
    - Growth applied to remaining balance

    Args:
        portfolio_start: Portfolio value at start of year
        contribution: Amount contributed this year
        withdrawal: Amount withdrawn this year
        return_rate: Expected annual return rate

    Returns:
        Tuple of (portfolio_end, growth_amount)
    """
    # Net cash flow at start of year
    balance_after_flows = portfolio_start + contribution - withdrawal

    # Prevent negative balance
    if balance_after_flows < 0:
        balance_after_flows = 0

    # Apply growth
    growth = balance_after_flows * return_rate
    portfolio_end = balance_after_flows + growth

    return portfolio_end, growth


def run_projection(inputs: RetirementInputs) -> pd.DataFrame:
    """
    Run a complete retirement projection from current age through life expectancy.

    This is the core projection engine that calculates year-by-year portfolio
    values, contributions, withdrawals, and Social Security income.

    Args:
        inputs: RetirementInputs dataclass with all projection parameters

    Returns:
        DataFrame with columns:
        - age: Age during this year
        - year: Calendar year number (0 = today)
        - phase: 'accumulation' or 'retirement'
        - portfolio_start: Portfolio value at start of year
        - contributions: Total contributions this year
        - growth: Investment growth this year
        - withdrawal_nominal: Withdrawal in nominal dollars
        - withdrawal_today: Withdrawal in today's dollars
        - social_security: Social Security income this year
        - net_withdrawal: Withdrawal minus Social Security
        - portfolio_end: Portfolio value at end of year
    """
    years_to_retirement = inputs.retirement_age - inputs.current_age
    years_in_retirement = inputs.life_expectancy - inputs.retirement_age
    total_years = inputs.life_expectancy - inputs.current_age

    # Calculate starting portfolio
    if inputs.include_home_equity:
        starting_portfolio = inputs.balances.total
    else:
        starting_portfolio = inputs.balances.total - inputs.balances.home_equity

    # Calculate adjusted Social Security benefit
    ss_monthly_adjusted = calculate_social_security_adjustment(
        inputs.social_security_monthly,
        inputs.social_security_start_age
    )
    ss_annual = ss_monthly_adjusted * 12

    # Build year-by-year projection
    results = []
    portfolio = starting_portfolio

    for year in range(total_years + 1):
        age = inputs.current_age + year
        is_retirement = age >= inputs.retirement_age

        # Determine phase
        phase = 'retirement' if is_retirement else 'accumulation'

        # Calculate contributions (only during accumulation)
        if is_retirement:
            contributions = 0
        else:
            # Base contributions
            contributions = (
                inputs.contributions.contribution_401k +
                inputs.contributions.employer_match +
                inputs.contributions.contribution_ira +
                inputs.contributions.contribution_roth +
                inputs.contributions.contribution_brokerage +
                inputs.contributions.contribution_cash
            )
            # Add catch-up contributions if age 50+
            if age >= 50:
                contributions += 7500  # 401k catch-up
                contributions += 1000  # IRA catch-up

        # Calculate withdrawal (only during retirement)
        if is_retirement:
            # Nominal withdrawal = target income inflated from today
            withdrawal_nominal = inflate_to_future(
                inputs.target_income_today,
                year,
                inputs.inflation_rate
            )
            withdrawal_today = inputs.target_income_today
        else:
            withdrawal_nominal = 0
            withdrawal_today = 0

        # Calculate Social Security (only after SS start age)
        if age >= inputs.social_security_start_age and is_retirement:
            # SS is inflation-adjusted by government (COLA)
            # Inflate from retirement start to current year
            years_since_retirement = age - inputs.retirement_age
            social_security = inflate_to_future(
                ss_annual,
                years_since_retirement,
                inputs.inflation_rate
            )
        else:
            social_security = 0

        # Net withdrawal needed from portfolio
        net_withdrawal = max(0, withdrawal_nominal - social_security)

        # Select return rate based on phase
        return_rate = (
            inputs.post_retirement_return if is_retirement
            else inputs.pre_retirement_return
        )

        # Project this year
        portfolio_start = portfolio
        portfolio_end, growth = project_single_year(
            portfolio_start,
            contributions,
            net_withdrawal,
            return_rate
        )

        results.append({
            'age': age,
            'year': year,
            'phase': phase,
            'portfolio_start': portfolio_start,
            'contributions': contributions,
            'growth': growth,
            'withdrawal_nominal': withdrawal_nominal,
            'withdrawal_today': withdrawal_today,
            'social_security': social_security,
            'net_withdrawal': net_withdrawal,
            'portfolio_end': portfolio_end
        })

        portfolio = portfolio_end

    return pd.DataFrame(results)


def calculate_retirement_readiness(
    projection_df: pd.DataFrame,
    target_income_today: float
) -> Dict:
    """
    Calculate key retirement readiness metrics from a projection.

    Args:
        projection_df: DataFrame from run_projection()
        target_income_today: Target annual income in today's dollars

    Returns:
        Dict with:
        - portfolio_at_retirement: Portfolio value when retirement starts
        - final_portfolio: Portfolio value at life expectancy
        - money_lasts: True if portfolio stays positive
        - years_portfolio_lasts: Years until portfolio runs out (or 'lifetime')
        - total_ss_income: Total Social Security received
        - total_withdrawals: Total withdrawn from portfolio
        - implied_withdrawal_rate: First year withdrawal / portfolio at retirement
    """
    retirement_df = projection_df[projection_df['phase'] == 'retirement']

    if len(retirement_df) == 0:
        return {
            'portfolio_at_retirement': 0,
            'final_portfolio': 0,
            'money_lasts': False,
            'years_portfolio_lasts': 0,
            'total_ss_income': 0,
            'total_withdrawals': 0,
            'implied_withdrawal_rate': 0
        }

    portfolio_at_retirement = retirement_df.iloc[0]['portfolio_start']
    final_portfolio = retirement_df.iloc[-1]['portfolio_end']

    # Check if money runs out
    depleted_rows = retirement_df[retirement_df['portfolio_end'] <= 0]
    if len(depleted_rows) > 0:
        years_portfolio_lasts = depleted_rows.iloc[0]['age'] - retirement_df.iloc[0]['age']
        money_lasts = False
    else:
        years_portfolio_lasts = len(retirement_df)
        money_lasts = True

    # First year withdrawal rate
    first_year_withdrawal = retirement_df.iloc[0]['net_withdrawal']
    implied_withdrawal_rate = (
        first_year_withdrawal / portfolio_at_retirement
        if portfolio_at_retirement > 0 else 0
    )

    return {
        'portfolio_at_retirement': portfolio_at_retirement,
        'final_portfolio': final_portfolio,
        'money_lasts': money_lasts,
        'years_portfolio_lasts': years_portfolio_lasts,
        'total_ss_income': retirement_df['social_security'].sum(),
        'total_withdrawals': retirement_df['net_withdrawal'].sum(),
        'implied_withdrawal_rate': implied_withdrawal_rate
    }


def calculate_four_percent_comparison(
    portfolio_at_retirement: float,
    inflation_rate: float,
    years_in_retirement: int
) -> List[float]:
    """
    Calculate 4% rule withdrawals for comparison.

    The 4% rule: withdraw 4% of initial portfolio in year 1,
    then adjust for inflation each subsequent year.

    Args:
        portfolio_at_retirement: Portfolio value at retirement start
        inflation_rate: Annual inflation rate
        years_in_retirement: Number of years in retirement

    Returns:
        List of annual withdrawal amounts (nominal dollars)
    """
    initial_withdrawal = portfolio_at_retirement * 0.04
    withdrawals = []

    for year in range(years_in_retirement):
        withdrawal = inflate_to_future(initial_withdrawal, year, inflation_rate)
        withdrawals.append(withdrawal)

    return withdrawals
