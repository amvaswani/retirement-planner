"""
Inflation adjustment calculations for retirement planning.

This module handles converting between today's dollars and future nominal dollars,
as well as calculating inflation-adjusted values over time.
"""

import numpy as np
from typing import List, Tuple


def inflate_to_future(
    amount_today: float,
    years: int,
    inflation_rate: float = 0.03
) -> float:
    """
    Convert an amount in today's dollars to nominal dollars in a future year.

    Formula: Future Value = Present Value × (1 + inflation_rate)^years

    Args:
        amount_today: Amount in today's dollars
        years: Number of years in the future
        inflation_rate: Annual inflation rate (default 3%)

    Returns:
        Amount in nominal dollars for that future year

    Example:
        $80,000 today → $124,718 in 15 years at 3% inflation
        inflate_to_future(80000, 15, 0.03) = 124,717.85
    """
    return amount_today * ((1 + inflation_rate) ** years)


def deflate_to_today(
    amount_future: float,
    years: int,
    inflation_rate: float = 0.03
) -> float:
    """
    Convert a future nominal amount back to today's dollars.

    Formula: Present Value = Future Value / (1 + inflation_rate)^years

    Args:
        amount_future: Amount in future nominal dollars
        years: Number of years in the future
        inflation_rate: Annual inflation rate (default 3%)

    Returns:
        Amount in today's dollars
    """
    return amount_future / ((1 + inflation_rate) ** years)


def generate_inflation_series(
    base_amount: float,
    start_year: int,
    end_year: int,
    inflation_rate: float = 0.03
) -> List[Tuple[int, float, float]]:
    """
    Generate a series of inflation-adjusted values from start to end year.

    Args:
        base_amount: Amount in today's dollars
        start_year: First year to calculate (0 = today)
        end_year: Last year to calculate
        inflation_rate: Annual inflation rate

    Returns:
        List of tuples: (year, nominal_amount, todays_dollars_equivalent)
    """
    series = []
    for year in range(start_year, end_year + 1):
        nominal = inflate_to_future(base_amount, year, inflation_rate)
        # The today's dollars equivalent is always the base amount
        series.append((year, nominal, base_amount))
    return series


def calculate_retirement_withdrawals(
    target_income_today: float,
    years_to_retirement: int,
    years_in_retirement: int,
    inflation_rate: float = 0.03
) -> List[dict]:
    """
    Calculate the inflation-adjusted withdrawal amounts for each year of retirement.

    The key insight: if you want $80,000/year in TODAY's purchasing power during
    retirement, the nominal amount you withdraw must increase each year to keep
    up with inflation.

    Args:
        target_income_today: Desired annual income in today's dollars
        years_to_retirement: Years until retirement starts
        years_in_retirement: Expected years in retirement
        inflation_rate: Annual inflation rate

    Returns:
        List of dicts with year, nominal_withdrawal, and todays_dollars columns
    """
    withdrawals = []

    for year_in_retirement in range(years_in_retirement):
        # Total years of inflation from today
        total_years = years_to_retirement + year_in_retirement

        # Nominal withdrawal needed to maintain today's purchasing power
        nominal_withdrawal = inflate_to_future(
            target_income_today,
            total_years,
            inflation_rate
        )

        withdrawals.append({
            'retirement_year': year_in_retirement + 1,
            'years_from_today': total_years,
            'nominal_withdrawal': nominal_withdrawal,
            'todays_dollars': target_income_today
        })

    return withdrawals


def calculate_real_return(
    nominal_return: float,
    inflation_rate: float = 0.03
) -> float:
    """
    Calculate the real (inflation-adjusted) rate of return.

    Formula: Real Return = (1 + Nominal) / (1 + Inflation) - 1

    Args:
        nominal_return: Nominal rate of return (e.g., 0.08 for 8%)
        inflation_rate: Annual inflation rate

    Returns:
        Real rate of return

    Example:
        8% nominal - 3% inflation ≈ 4.85% real return
    """
    return (1 + nominal_return) / (1 + inflation_rate) - 1
