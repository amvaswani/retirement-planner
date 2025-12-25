"""
Tax modeling for retirement planning.

This module estimates federal income taxes on retirement withdrawals,
considering different tax treatments for various account types.
"""

from typing import Dict, List, Tuple
from dataclasses import dataclass
import numpy as np


# 2024 Federal Tax Brackets (Single filer - can extend for married)
# Format: (upper_bound, rate)
TAX_BRACKETS_2024_SINGLE = [
    (11_600, 0.10),
    (47_150, 0.12),
    (100_525, 0.22),
    (191_950, 0.24),
    (243_725, 0.32),
    (609_350, 0.35),
    (float('inf'), 0.37)
]

TAX_BRACKETS_2024_MARRIED = [
    (23_200, 0.10),
    (94_300, 0.12),
    (201_050, 0.22),
    (383_900, 0.24),
    (487_450, 0.32),
    (731_200, 0.35),
    (float('inf'), 0.37)
]

# Long-term capital gains brackets (2024)
LTCG_BRACKETS_2024_SINGLE = [
    (47_025, 0.00),   # 0% rate
    (518_900, 0.15),  # 15% rate
    (float('inf'), 0.20)  # 20% rate
]

LTCG_BRACKETS_2024_MARRIED = [
    (94_050, 0.00),
    (583_750, 0.15),
    (float('inf'), 0.20)
]

# Standard deduction (2024)
STANDARD_DEDUCTION_SINGLE = 14_600
STANDARD_DEDUCTION_MARRIED = 29_200

# Additional deduction for 65+ (2024)
ADDITIONAL_DEDUCTION_65_SINGLE = 1_950
ADDITIONAL_DEDUCTION_65_MARRIED = 1_550  # Per spouse


@dataclass
class TaxEstimate:
    """Detailed tax estimate breakdown."""
    gross_income: float
    taxable_income: float
    federal_tax: float
    effective_rate: float
    marginal_rate: float
    after_tax_income: float
    breakdown: Dict[str, float]  # Tax by bracket


def calculate_federal_tax(
    taxable_income: float,
    filing_status: str = "single",
    brackets: List[Tuple[float, float]] = None
) -> Tuple[float, float, Dict[str, float]]:
    """
    Calculate federal income tax using progressive brackets.

    Args:
        taxable_income: Income after deductions
        filing_status: "single" or "married"
        brackets: Optional custom brackets, otherwise uses 2024 brackets

    Returns:
        Tuple of (total_tax, marginal_rate, breakdown_by_bracket)
    """
    if brackets is None:
        brackets = (
            TAX_BRACKETS_2024_MARRIED if filing_status == "married"
            else TAX_BRACKETS_2024_SINGLE
        )

    if taxable_income <= 0:
        return 0, 0, {}

    total_tax = 0
    remaining_income = taxable_income
    prev_bound = 0
    breakdown = {}
    marginal_rate = 0

    for upper_bound, rate in brackets:
        bracket_income = min(remaining_income, upper_bound - prev_bound)
        if bracket_income <= 0:
            break

        bracket_tax = bracket_income * rate
        total_tax += bracket_tax
        breakdown[f"{int(rate*100)}%"] = bracket_tax
        marginal_rate = rate

        remaining_income -= bracket_income
        prev_bound = upper_bound

        if remaining_income <= 0:
            break

    return total_tax, marginal_rate, breakdown


def calculate_capital_gains_tax(
    gains: float,
    other_income: float,
    filing_status: str = "single"
) -> float:
    """
    Calculate long-term capital gains tax.

    Capital gains are taxed at preferential rates, but the rate depends
    on your total income (including the gains).

    Args:
        gains: Long-term capital gains
        other_income: Other taxable income
        filing_status: "single" or "married"

    Returns:
        Capital gains tax owed
    """
    brackets = (
        LTCG_BRACKETS_2024_MARRIED if filing_status == "married"
        else LTCG_BRACKETS_2024_SINGLE
    )

    # Determine starting point based on other income
    total_income = other_income + gains

    tax = 0
    remaining_gains = gains

    for upper_bound, rate in brackets:
        if other_income >= upper_bound:
            continue

        # How much room in this bracket?
        bracket_start = max(other_income, 0)
        if upper_bound == float('inf'):
            bracket_space = remaining_gains
        else:
            bracket_space = upper_bound - bracket_start

        gains_in_bracket = min(remaining_gains, bracket_space)
        if gains_in_bracket <= 0:
            continue

        tax += gains_in_bracket * rate
        remaining_gains -= gains_in_bracket
        other_income = upper_bound  # Move up for next bracket

        if remaining_gains <= 0:
            break

    return tax


def estimate_retirement_taxes(
    traditional_withdrawal: float,
    roth_withdrawal: float,
    taxable_withdrawal: float,
    taxable_cost_basis_ratio: float = 0.5,  # What % is cost basis (not taxed)
    social_security: float = 0,
    other_income: float = 0,
    filing_status: str = "single",
    age: int = 65
) -> TaxEstimate:
    """
    Estimate taxes on retirement withdrawals from different account types.

    Tax treatment:
    - Traditional 401k/IRA: Fully taxed as ordinary income
    - Roth: Tax-free (qualified distributions)
    - Taxable brokerage: Only gains taxed, at capital gains rates

    Args:
        traditional_withdrawal: Amount from traditional 401k/IRA
        roth_withdrawal: Amount from Roth accounts (tax-free)
        taxable_withdrawal: Amount from taxable brokerage
        taxable_cost_basis_ratio: % of taxable withdrawal that is cost basis
        social_security: Annual Social Security income
        other_income: Any other taxable income
        filing_status: "single" or "married"
        age: Current age (affects deductions)

    Returns:
        TaxEstimate with full breakdown
    """
    # Calculate taxable portion of Social Security (up to 85% can be taxed)
    ss_taxable = calculate_taxable_social_security(
        social_security, traditional_withdrawal + other_income, filing_status
    )

    # Calculate taxable gains from brokerage
    taxable_gains = taxable_withdrawal * (1 - taxable_cost_basis_ratio)

    # Total ordinary income
    ordinary_income = traditional_withdrawal + ss_taxable + other_income

    # Calculate deductions
    if filing_status == "married":
        deduction = STANDARD_DEDUCTION_MARRIED
        if age >= 65:
            deduction += ADDITIONAL_DEDUCTION_65_MARRIED * 2  # Both spouses
    else:
        deduction = STANDARD_DEDUCTION_SINGLE
        if age >= 65:
            deduction += ADDITIONAL_DEDUCTION_65_SINGLE

    # Taxable income (ordinary income portion)
    taxable_ordinary = max(0, ordinary_income - deduction)

    # Calculate taxes
    ordinary_tax, marginal_rate, breakdown = calculate_federal_tax(
        taxable_ordinary, filing_status
    )

    # Capital gains tax (uses remaining bracket space)
    cap_gains_tax = calculate_capital_gains_tax(
        taxable_gains, taxable_ordinary, filing_status
    )

    total_tax = ordinary_tax + cap_gains_tax

    # Gross income (all withdrawals + SS)
    gross_income = traditional_withdrawal + roth_withdrawal + taxable_withdrawal + social_security

    # Effective rate
    effective_rate = total_tax / gross_income if gross_income > 0 else 0

    return TaxEstimate(
        gross_income=gross_income,
        taxable_income=taxable_ordinary + taxable_gains,
        federal_tax=total_tax,
        effective_rate=effective_rate,
        marginal_rate=marginal_rate,
        after_tax_income=gross_income - total_tax,
        breakdown={
            'ordinary_income_tax': ordinary_tax,
            'capital_gains_tax': cap_gains_tax,
            'ss_taxable_portion': ss_taxable,
            **breakdown
        }
    )


def calculate_taxable_social_security(
    ss_income: float,
    other_income: float,
    filing_status: str = "single"
) -> float:
    """
    Calculate taxable portion of Social Security benefits.

    The amount of SS that's taxable depends on your "combined income":
    Combined Income = AGI + Nontaxable Interest + 50% of SS Benefits

    For single filers:
    - Below $25,000: 0% taxable
    - $25,000-$34,000: Up to 50% taxable
    - Above $34,000: Up to 85% taxable

    For married filing jointly:
    - Below $32,000: 0% taxable
    - $32,000-$44,000: Up to 50% taxable
    - Above $44,000: Up to 85% taxable
    """
    if ss_income <= 0:
        return 0

    # Combined income (simplified - using other_income as proxy for AGI)
    combined = other_income + (ss_income * 0.5)

    if filing_status == "married":
        threshold1 = 32_000
        threshold2 = 44_000
    else:
        threshold1 = 25_000
        threshold2 = 34_000

    if combined < threshold1:
        return 0
    elif combined < threshold2:
        # Up to 50% taxable
        taxable = min(ss_income * 0.5, (combined - threshold1) * 0.5)
        return taxable
    else:
        # Up to 85% taxable
        taxable = min(
            ss_income * 0.85,
            (combined - threshold2) * 0.85 + (threshold2 - threshold1) * 0.5
        )
        return taxable


def calculate_gross_needed_for_net(
    target_after_tax: float,
    filing_status: str = "single",
    age: int = 65,
    social_security: float = 0,
    account_type: str = "traditional"
) -> float:
    """
    Calculate gross withdrawal needed to achieve target after-tax income.

    Uses iterative approach since tax calculation is progressive.

    Args:
        target_after_tax: Desired after-tax income
        filing_status: "single" or "married"
        age: Current age
        social_security: Social Security income
        account_type: "traditional", "roth", or "taxable"

    Returns:
        Gross withdrawal needed
    """
    if account_type == "roth":
        # Roth withdrawals are tax-free
        return max(0, target_after_tax - social_security)

    # For traditional accounts, iterate to find gross amount
    # Start with estimate assuming ~25% effective rate
    gross_estimate = (target_after_tax - social_security) * 1.25

    for _ in range(10):  # Iterate to converge
        if account_type == "traditional":
            tax_estimate = estimate_retirement_taxes(
                traditional_withdrawal=gross_estimate,
                roth_withdrawal=0,
                taxable_withdrawal=0,
                social_security=social_security,
                filing_status=filing_status,
                age=age
            )
        else:  # taxable
            tax_estimate = estimate_retirement_taxes(
                traditional_withdrawal=0,
                roth_withdrawal=0,
                taxable_withdrawal=gross_estimate,
                social_security=social_security,
                filing_status=filing_status,
                age=age
            )

        after_tax = tax_estimate.after_tax_income
        error = target_after_tax - after_tax

        if abs(error) < 100:  # Close enough
            break

        # Adjust estimate
        gross_estimate += error * 1.2

    return max(0, gross_estimate)


def project_taxes_over_retirement(
    starting_balances: Dict[str, float],
    annual_withdrawal_target: float,
    years: int,
    social_security_annual: float,
    filing_status: str = "single",
    starting_age: int = 65,
    inflation_rate: float = 0.03,
    withdrawal_order: List[str] = None
) -> List[Dict]:
    """
    Project taxes year-by-year through retirement.

    Args:
        starting_balances: Dict with 'traditional', 'roth', 'taxable' balances
        annual_withdrawal_target: Target withdrawal in today's dollars
        years: Number of years to project
        social_security_annual: Annual SS benefit
        filing_status: Tax filing status
        starting_age: Age at start of retirement
        inflation_rate: Annual inflation rate
        withdrawal_order: Order to withdraw from accounts

    Returns:
        List of yearly tax projections
    """
    if withdrawal_order is None:
        withdrawal_order = ['taxable', 'traditional', 'roth']

    balances = starting_balances.copy()
    results = []

    for year in range(years):
        age = starting_age + year

        # Inflate withdrawal target
        withdrawal_needed = annual_withdrawal_target * ((1 + inflation_rate) ** year)

        # Inflate SS (COLA adjustments)
        ss = social_security_annual * ((1 + inflation_rate) ** year)

        # Remaining needed from portfolio
        needed_from_portfolio = max(0, withdrawal_needed - ss)

        # Withdraw in order
        withdrawals = {'traditional': 0, 'roth': 0, 'taxable': 0}
        remaining_need = needed_from_portfolio

        for account in withdrawal_order:
            if remaining_need <= 0:
                break
            available = balances.get(account, 0)
            withdraw = min(available, remaining_need)
            withdrawals[account] = withdraw
            balances[account] = available - withdraw
            remaining_need -= withdraw

        # Calculate taxes
        tax_estimate = estimate_retirement_taxes(
            traditional_withdrawal=withdrawals['traditional'],
            roth_withdrawal=withdrawals['roth'],
            taxable_withdrawal=withdrawals['taxable'],
            social_security=ss,
            filing_status=filing_status,
            age=age
        )

        results.append({
            'year': year + 1,
            'age': age,
            'withdrawal_target': withdrawal_needed,
            'social_security': ss,
            'from_traditional': withdrawals['traditional'],
            'from_roth': withdrawals['roth'],
            'from_taxable': withdrawals['taxable'],
            'federal_tax': tax_estimate.federal_tax,
            'effective_rate': tax_estimate.effective_rate,
            'after_tax_income': tax_estimate.after_tax_income,
            'remaining_traditional': balances.get('traditional', 0),
            'remaining_roth': balances.get('roth', 0),
            'remaining_taxable': balances.get('taxable', 0)
        })

    return results
