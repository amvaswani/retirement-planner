"""
Sensitivity analysis for retirement planning.

This module analyzes how changes in key assumptions affect retirement outcomes,
helping identify which factors have the biggest impact on success.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import itertools

from .montecarlo import MonteCarloParams, run_monte_carlo_simulation


@dataclass
class SensitivityResult:
    """Result of a single sensitivity test."""
    variable: str
    value: float
    value_label: str
    success_rate: float
    median_final_portfolio: float
    percentile_10: float
    percentile_90: float


@dataclass
class SensitivityAnalysis:
    """Complete sensitivity analysis results."""
    baseline_success_rate: float
    results: List[SensitivityResult]
    tornado_data: Dict[str, Tuple[float, float]]  # Variable -> (low impact, high impact)
    most_sensitive_variable: str
    sensitivity_matrix: pd.DataFrame


def run_sensitivity_analysis(
    starting_portfolio: float,
    years_to_retirement: int,
    years_in_retirement: int,
    annual_contribution: float,
    target_income_today: float,
    social_security_annual: float,
    ss_start_year: int = 0,
    base_params: MonteCarloParams = None,
    num_simulations: int = 500
) -> SensitivityAnalysis:
    """
    Run comprehensive sensitivity analysis on retirement plan.

    Tests variations in:
    - Investment returns (+/- 2%)
    - Retirement age (+/- 2 years)
    - Spending level (+/- 10%, +/- 20%)
    - Inflation rate (2%, 3%, 4%)
    - Savings rate (+/- 20%)

    Args:
        starting_portfolio: Current portfolio value
        years_to_retirement: Years until retirement
        years_in_retirement: Expected years in retirement
        annual_contribution: Annual savings
        target_income_today: Target retirement income
        social_security_annual: Expected SS income
        ss_start_year: Year in retirement when SS starts
        base_params: Baseline Monte Carlo parameters
        num_simulations: Simulations per scenario (fewer for speed)

    Returns:
        SensitivityAnalysis with all results
    """
    if base_params is None:
        base_params = MonteCarloParams(num_simulations=num_simulations)

    results = []
    tornado_data = {}

    # Define test scenarios
    scenarios = {
        'Returns (Pre-Ret)': [
            (-0.02, f"{(base_params.mean_return_pre - 0.02)*100:.0f}%"),
            (0, f"{base_params.mean_return_pre*100:.0f}% (baseline)"),
            (0.02, f"{(base_params.mean_return_pre + 0.02)*100:.0f}%")
        ],
        'Returns (Post-Ret)': [
            (-0.02, f"{(base_params.mean_return_post - 0.02)*100:.0f}%"),
            (0, f"{base_params.mean_return_post*100:.0f}% (baseline)"),
            (0.02, f"{(base_params.mean_return_post + 0.02)*100:.0f}%")
        ],
        'Retirement Age': [
            (-2, f"{years_to_retirement - 2} years to go"),
            (0, f"{years_to_retirement} years (baseline)"),
            (2, f"{years_to_retirement + 2} years to go")
        ],
        'Spending Level': [
            (-0.20, "-20%"),
            (-0.10, "-10%"),
            (0, "Baseline"),
            (0.10, "+10%"),
            (0.20, "+20%")
        ],
        'Inflation Rate': [
            (-0.01, "2%"),
            (0, "3% (baseline)"),
            (0.01, "4%")
        ],
        'Savings Rate': [
            (-0.20, "-20%"),
            (0, "Baseline"),
            (0.20, "+20%")
        ]
    }

    # Run baseline
    baseline_result = run_monte_carlo_simulation(
        starting_portfolio=starting_portfolio,
        years_to_retirement=years_to_retirement,
        years_in_retirement=years_in_retirement,
        annual_contribution=annual_contribution,
        target_income_today=target_income_today,
        social_security_annual=social_security_annual,
        ss_start_year=ss_start_year,
        params=base_params,
        seed=42
    )
    baseline_success = baseline_result.success_rate

    # Run each scenario
    for variable, variations in scenarios.items():
        var_results = []

        for delta, label in variations:
            # Create modified parameters
            test_params = MonteCarloParams(
                num_simulations=num_simulations,
                mean_return_pre=base_params.mean_return_pre,
                std_dev_pre=base_params.std_dev_pre,
                mean_return_post=base_params.mean_return_post,
                std_dev_post=base_params.std_dev_post,
                mean_inflation=base_params.mean_inflation
            )

            test_years_to_ret = years_to_retirement
            test_years_in_ret = years_in_retirement
            test_contribution = annual_contribution
            test_target = target_income_today

            # Apply the variation
            if variable == 'Returns (Pre-Ret)':
                test_params.mean_return_pre += delta
            elif variable == 'Returns (Post-Ret)':
                test_params.mean_return_post += delta
            elif variable == 'Retirement Age':
                test_years_to_ret = max(1, years_to_retirement + int(delta))
                test_years_in_ret = years_in_retirement - int(delta)
            elif variable == 'Spending Level':
                test_target = target_income_today * (1 + delta)
            elif variable == 'Inflation Rate':
                test_params.mean_inflation += delta
            elif variable == 'Savings Rate':
                test_contribution = annual_contribution * (1 + delta)

            # Run simulation
            result = run_monte_carlo_simulation(
                starting_portfolio=starting_portfolio,
                years_to_retirement=test_years_to_ret,
                years_in_retirement=test_years_in_ret,
                annual_contribution=test_contribution,
                target_income_today=test_target,
                social_security_annual=social_security_annual,
                ss_start_year=ss_start_year,
                params=test_params,
                seed=42
            )

            sensitivity_result = SensitivityResult(
                variable=variable,
                value=delta,
                value_label=label,
                success_rate=result.success_rate,
                median_final_portfolio=result.median_final_portfolio,
                percentile_10=result.percentile_10_final,
                percentile_90=result.percentile_90_final
            )
            results.append(sensitivity_result)
            var_results.append((delta, result.success_rate))

        # Calculate tornado data (impact range)
        if len(var_results) >= 2:
            success_rates = [r[1] for r in var_results]
            tornado_data[variable] = (min(success_rates), max(success_rates))

    # Find most sensitive variable
    sensitivities = {
        var: abs(high - low)
        for var, (low, high) in tornado_data.items()
    }
    most_sensitive = max(sensitivities.keys(), key=lambda k: sensitivities[k])

    # Create sensitivity matrix
    matrix_data = []
    for r in results:
        matrix_data.append({
            'Variable': r.variable,
            'Scenario': r.value_label,
            'Success Rate': f"{r.success_rate*100:.1f}%",
            'Median Final Portfolio': f"${r.median_final_portfolio:,.0f}",
            '10th Percentile': f"${r.percentile_10:,.0f}",
            '90th Percentile': f"${r.percentile_90:,.0f}"
        })

    return SensitivityAnalysis(
        baseline_success_rate=baseline_success,
        results=results,
        tornado_data=tornado_data,
        most_sensitive_variable=most_sensitive,
        sensitivity_matrix=pd.DataFrame(matrix_data)
    )


def create_scenario_grid(
    starting_portfolio: float,
    years_to_retirement: int,
    years_in_retirement: int,
    annual_contribution: float,
    target_income_today: float,
    social_security_annual: float,
    return_rates: List[float] = [0.05, 0.07, 0.09],
    spending_levels: List[float] = [0.8, 1.0, 1.2],
    num_simulations: int = 300
) -> pd.DataFrame:
    """
    Create a grid showing success rates across return/spending combinations.

    Args:
        starting_portfolio: Current portfolio
        years_to_retirement: Years to retirement
        years_in_retirement: Years in retirement
        annual_contribution: Annual savings
        target_income_today: Target retirement income
        social_security_annual: SS income
        return_rates: List of return rates to test
        spending_levels: List of spending multipliers to test
        num_simulations: Simulations per scenario

    Returns:
        DataFrame with success rates grid
    """
    grid_data = []

    for return_rate in return_rates:
        row = {'Return Rate': f"{return_rate*100:.0f}%"}

        for spending_mult in spending_levels:
            params = MonteCarloParams(
                num_simulations=num_simulations,
                mean_return_pre=return_rate + 0.02,  # Slightly higher pre-retirement
                mean_return_post=return_rate
            )

            result = run_monte_carlo_simulation(
                starting_portfolio=starting_portfolio,
                years_to_retirement=years_to_retirement,
                years_in_retirement=years_in_retirement,
                annual_contribution=annual_contribution,
                target_income_today=target_income_today * spending_mult,
                social_security_annual=social_security_annual,
                ss_start_year=0,
                params=params,
                seed=42
            )

            col_name = f"Spending {int(spending_mult*100)}%"
            row[col_name] = f"{result.success_rate*100:.0f}%"

        grid_data.append(row)

    return pd.DataFrame(grid_data)


def calculate_breakeven_scenarios(
    starting_portfolio: float,
    years_to_retirement: int,
    years_in_retirement: int,
    annual_contribution: float,
    target_income_today: float,
    social_security_annual: float,
    target_success_rate: float = 0.90,
    num_simulations: int = 500
) -> Dict:
    """
    Calculate what changes would be needed to achieve target success rate.

    Args:
        starting_portfolio: Current portfolio
        years_to_retirement: Years to retirement
        years_in_retirement: Years in retirement
        annual_contribution: Annual savings
        target_income_today: Target income
        social_security_annual: SS income
        target_success_rate: Desired success rate
        num_simulations: Simulations per test

    Returns:
        Dict with breakeven values for each variable
    """
    base_params = MonteCarloParams(num_simulations=num_simulations)

    # Get baseline
    baseline = run_monte_carlo_simulation(
        starting_portfolio=starting_portfolio,
        years_to_retirement=years_to_retirement,
        years_in_retirement=years_in_retirement,
        annual_contribution=annual_contribution,
        target_income_today=target_income_today,
        social_security_annual=social_security_annual,
        ss_start_year=0,
        params=base_params,
        seed=42
    )

    breakeven = {
        'current_success_rate': baseline.success_rate,
        'target_success_rate': target_success_rate,
        'gap': target_success_rate - baseline.success_rate
    }

    if baseline.success_rate >= target_success_rate:
        breakeven['status'] = 'Already at or above target'
        return breakeven

    # Binary search for each variable
    # 1. Spending reduction needed
    low, high = 0.5, 1.0
    for _ in range(10):
        mid = (low + high) / 2
        result = run_monte_carlo_simulation(
            starting_portfolio=starting_portfolio,
            years_to_retirement=years_to_retirement,
            years_in_retirement=years_in_retirement,
            annual_contribution=annual_contribution,
            target_income_today=target_income_today * mid,
            social_security_annual=social_security_annual,
            ss_start_year=0,
            params=base_params,
            seed=42
        )
        if result.success_rate >= target_success_rate:
            low = mid
        else:
            high = mid

    breakeven['spending_reduction'] = {
        'multiplier': low,
        'new_target': target_income_today * low,
        'reduction_amount': target_income_today * (1 - low)
    }

    # 2. Additional years of work needed
    for extra_years in range(0, 11):
        result = run_monte_carlo_simulation(
            starting_portfolio=starting_portfolio,
            years_to_retirement=years_to_retirement + extra_years,
            years_in_retirement=years_in_retirement - extra_years,
            annual_contribution=annual_contribution,
            target_income_today=target_income_today,
            social_security_annual=social_security_annual,
            ss_start_year=0,
            params=base_params,
            seed=42
        )
        if result.success_rate >= target_success_rate:
            breakeven['extra_working_years'] = extra_years
            break
    else:
        breakeven['extra_working_years'] = ">10 years"

    # 3. Additional savings needed
    low, high = 1.0, 3.0
    for _ in range(10):
        mid = (low + high) / 2
        result = run_monte_carlo_simulation(
            starting_portfolio=starting_portfolio,
            years_to_retirement=years_to_retirement,
            years_in_retirement=years_in_retirement,
            annual_contribution=annual_contribution * mid,
            target_income_today=target_income_today,
            social_security_annual=social_security_annual,
            ss_start_year=0,
            params=base_params,
            seed=42
        )
        if result.success_rate >= target_success_rate:
            high = mid
        else:
            low = mid

    breakeven['savings_increase'] = {
        'multiplier': high,
        'new_contribution': annual_contribution * high,
        'additional_amount': annual_contribution * (high - 1)
    }

    return breakeven
