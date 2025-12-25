"""
Monte Carlo simulation for retirement planning.

This module runs thousands of simulations with randomized returns to estimate
the probability of retirement success and show the range of possible outcomes.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class MonteCarloParams:
    """Parameters for Monte Carlo simulation."""
    num_simulations: int = 1000
    mean_return_pre: float = 0.10  # 10% average for stocks
    std_dev_pre: float = 0.15      # 15% standard deviation
    mean_return_post: float = 0.07  # 7% average (more conservative)
    std_dev_post: float = 0.10     # 10% standard deviation
    mean_inflation: float = 0.03
    std_dev_inflation: float = 0.01  # Inflation volatility


@dataclass
class MonteCarloResults:
    """Results from Monte Carlo simulation."""
    success_rate: float  # Percentage of simulations where money lasts
    median_final_portfolio: float
    percentile_10_final: float
    percentile_90_final: float
    median_portfolio_at_retirement: float
    portfolio_paths: np.ndarray  # Shape: (num_simulations, num_years)
    years_until_depletion: np.ndarray  # Years until money runs out for each sim
    final_portfolios: np.ndarray  # Final portfolio value for each simulation


def generate_random_returns(
    num_years: int,
    num_simulations: int,
    mean_return: float,
    std_dev: float,
    seed: Optional[int] = None
) -> np.ndarray:
    """
    Generate random annual returns using log-normal distribution.

    Log-normal is more realistic than normal because:
    - Returns can't go below -100%
    - Matches historical return distributions better

    Args:
        num_years: Number of years to simulate
        num_simulations: Number of simulation runs
        mean_return: Expected average annual return
        std_dev: Standard deviation of returns
        seed: Random seed for reproducibility

    Returns:
        Array of shape (num_simulations, num_years) with annual returns
    """
    if seed is not None:
        np.random.seed(seed)

    # Convert arithmetic mean/std to log-normal parameters
    # This ensures the expected value matches what we want
    variance = std_dev ** 2
    mu = np.log((1 + mean_return) / np.sqrt(1 + variance / (1 + mean_return) ** 2))
    sigma = np.sqrt(np.log(1 + variance / (1 + mean_return) ** 2))

    # Generate log-normal returns
    log_returns = np.random.normal(mu, sigma, (num_simulations, num_years))
    returns = np.exp(log_returns) - 1

    return returns


def run_monte_carlo_simulation(
    starting_portfolio: float,
    years_to_retirement: int,
    years_in_retirement: int,
    annual_contribution: float,
    target_income_today: float,
    social_security_annual: float,
    ss_start_year: int,  # Year of retirement when SS starts (0 = at retirement)
    params: MonteCarloParams = None,
    seed: Optional[int] = None
) -> MonteCarloResults:
    """
    Run Monte Carlo simulation for retirement planning.

    This function runs many simulations of your retirement with different
    random returns each year to estimate the probability of success.

    Args:
        starting_portfolio: Current portfolio value
        years_to_retirement: Years until retirement
        years_in_retirement: Expected years in retirement
        annual_contribution: Annual contribution during accumulation
        target_income_today: Desired annual income in today's dollars
        social_security_annual: Annual SS benefit at full retirement age
        ss_start_year: Year of retirement when SS begins (0 = immediately)
        params: Monte Carlo parameters (returns, volatility, etc.)
        seed: Random seed for reproducibility

    Returns:
        MonteCarloResults with success rate, percentiles, and paths
    """
    if params is None:
        params = MonteCarloParams()

    total_years = years_to_retirement + years_in_retirement
    num_sims = params.num_simulations

    # Generate random returns for pre and post retirement
    pre_returns = generate_random_returns(
        years_to_retirement, num_sims,
        params.mean_return_pre, params.std_dev_pre, seed
    )

    post_returns = generate_random_returns(
        years_in_retirement, num_sims,
        params.mean_return_post, params.std_dev_post,
        seed + 1 if seed else None
    )

    # Generate random inflation rates
    inflation_rates = generate_random_returns(
        total_years, num_sims,
        params.mean_inflation, params.std_dev_inflation,
        seed + 2 if seed else None
    )
    # Clip inflation to reasonable bounds
    inflation_rates = np.clip(inflation_rates, 0, 0.10)

    # Initialize portfolio paths array
    portfolio_paths = np.zeros((num_sims, total_years + 1))
    portfolio_paths[:, 0] = starting_portfolio

    # Track when portfolios deplete
    depletion_year = np.full(num_sims, total_years + 1)  # Default: never depletes

    # Simulate accumulation phase
    for year in range(years_to_retirement):
        # Add contributions at start of year
        portfolio_paths[:, year] += annual_contribution

        # Apply returns
        portfolio_paths[:, year + 1] = portfolio_paths[:, year] * (1 + pre_returns[:, year])

    # Calculate cumulative inflation for withdrawal adjustments
    cumulative_inflation = np.cumprod(1 + inflation_rates, axis=1)

    # Simulate retirement phase
    for year in range(years_in_retirement):
        retirement_year = years_to_retirement + year

        # Calculate inflation-adjusted withdrawal
        # Withdrawal = target income × cumulative inflation from today
        withdrawal = target_income_today * cumulative_inflation[:, retirement_year]

        # Add Social Security if started
        if year >= ss_start_year:
            # SS gets COLA adjustments (approximate with inflation)
            ss_income = social_security_annual * cumulative_inflation[:, retirement_year] / cumulative_inflation[:, years_to_retirement]
        else:
            ss_income = 0

        # Net withdrawal from portfolio
        net_withdrawal = np.maximum(0, withdrawal - ss_income)

        # Withdraw from portfolio
        portfolio_after_withdrawal = portfolio_paths[:, retirement_year] - net_withdrawal

        # Track depletion
        newly_depleted = (portfolio_after_withdrawal <= 0) & (depletion_year == total_years + 1)
        depletion_year[newly_depleted] = retirement_year

        # Can't go negative
        portfolio_after_withdrawal = np.maximum(0, portfolio_after_withdrawal)

        # Apply returns to remaining balance
        portfolio_paths[:, retirement_year + 1] = (
            portfolio_after_withdrawal * (1 + post_returns[:, year])
        )

    # Calculate results
    final_portfolios = portfolio_paths[:, -1]
    portfolios_at_retirement = portfolio_paths[:, years_to_retirement]

    # Success = money lasts through retirement (final portfolio > 0)
    success_rate = np.mean(final_portfolios > 0)

    # Years until depletion (for failed simulations)
    years_until_depletion = depletion_year - years_to_retirement
    years_until_depletion = np.clip(years_until_depletion, 0, years_in_retirement)

    return MonteCarloResults(
        success_rate=success_rate,
        median_final_portfolio=np.median(final_portfolios),
        percentile_10_final=np.percentile(final_portfolios, 10),
        percentile_90_final=np.percentile(final_portfolios, 90),
        median_portfolio_at_retirement=np.median(portfolios_at_retirement),
        portfolio_paths=portfolio_paths,
        years_until_depletion=years_until_depletion,
        final_portfolios=final_portfolios
    )


def get_percentile_paths(
    portfolio_paths: np.ndarray,
    percentiles: List[int] = [10, 25, 50, 75, 90]
) -> Dict[int, np.ndarray]:
    """
    Extract percentile paths from Monte Carlo results.

    Args:
        portfolio_paths: Array of shape (num_simulations, num_years)
        percentiles: List of percentiles to extract

    Returns:
        Dictionary mapping percentile to path array
    """
    result = {}
    for p in percentiles:
        result[p] = np.percentile(portfolio_paths, p, axis=0)
    return result


def calculate_safe_withdrawal_rate(
    portfolio_at_retirement: float,
    years_in_retirement: int,
    target_success_rate: float = 0.90,
    params: MonteCarloParams = None,
    social_security_annual: float = 0,
    num_iterations: int = 20
) -> float:
    """
    Calculate the safe withdrawal rate for a given success probability.

    Uses binary search to find the withdrawal rate that achieves
    the target success rate.

    Args:
        portfolio_at_retirement: Portfolio value at retirement
        years_in_retirement: Expected years in retirement
        target_success_rate: Desired probability of success (e.g., 0.90)
        params: Monte Carlo parameters
        social_security_annual: Annual SS income
        num_iterations: Number of binary search iterations

    Returns:
        Safe withdrawal rate as a decimal (e.g., 0.035 for 3.5%)
    """
    if params is None:
        params = MonteCarloParams(num_simulations=500)  # Fewer for speed

    low_rate = 0.02
    high_rate = 0.08

    for _ in range(num_iterations):
        mid_rate = (low_rate + high_rate) / 2
        withdrawal = portfolio_at_retirement * mid_rate

        results = run_monte_carlo_simulation(
            starting_portfolio=portfolio_at_retirement,
            years_to_retirement=0,
            years_in_retirement=years_in_retirement,
            annual_contribution=0,
            target_income_today=withdrawal,
            social_security_annual=social_security_annual,
            ss_start_year=0,
            params=params
        )

        if results.success_rate > target_success_rate:
            low_rate = mid_rate
        else:
            high_rate = mid_rate

    return (low_rate + high_rate) / 2
