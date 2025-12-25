"""
Required Minimum Distribution (RMD) calculations.

Starting at age 73 (under SECURE 2.0 Act), owners of traditional IRAs and
401(k)s must take required minimum distributions. This module calculates
RMDs and identifies potential issues.
"""

from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


# IRS Uniform Lifetime Table (2024)
# Used when spouse is not sole beneficiary or spouse is not >10 years younger
# Format: {age: distribution_period}
UNIFORM_LIFETIME_TABLE = {
    72: 27.4, 73: 26.5, 74: 25.5, 75: 24.6, 76: 23.7, 77: 22.9,
    78: 22.0, 79: 21.1, 80: 20.2, 81: 19.4, 82: 18.5, 83: 17.7,
    84: 16.8, 85: 16.0, 86: 15.2, 87: 14.4, 88: 13.7, 89: 12.9,
    90: 12.2, 91: 11.5, 92: 10.8, 93: 10.1, 94: 9.5, 95: 8.9,
    96: 8.4, 97: 7.8, 98: 7.3, 99: 6.8, 100: 6.4, 101: 6.0,
    102: 5.6, 103: 5.2, 104: 4.9, 105: 4.6, 106: 4.3, 107: 4.1,
    108: 3.9, 109: 3.7, 110: 3.5, 111: 3.4, 112: 3.3, 113: 3.1,
    114: 3.0, 115: 2.9, 116: 2.8, 117: 2.7, 118: 2.5, 119: 2.3,
    120: 2.0
}

# RMD starting age under SECURE 2.0 Act
RMD_START_AGE = 73  # For those born 1951-1959
RMD_START_AGE_1960_PLUS = 75  # For those born 1960 or later (effective 2033)


@dataclass
class RMDCalculation:
    """Result of RMD calculation for a single year."""
    age: int
    account_balance: float
    distribution_period: float
    rmd_amount: float
    is_rmd_required: bool


@dataclass
class RMDWarning:
    """Warning about RMD issues."""
    age: int
    rmd_amount: float
    target_withdrawal: float
    excess_amount: float
    message: str


def get_distribution_period(age: int) -> float:
    """
    Get the distribution period from the Uniform Lifetime Table.

    Args:
        age: Current age

    Returns:
        Distribution period (divisor for RMD calculation)
    """
    if age < 72:
        return 0  # No RMD required
    elif age > 120:
        return 2.0  # Minimum period
    else:
        return UNIFORM_LIFETIME_TABLE.get(age, 2.0)


def calculate_rmd(
    account_balance: float,
    age: int,
    birth_year: int = 1960
) -> RMDCalculation:
    """
    Calculate Required Minimum Distribution for a given year.

    RMD = Account Balance (as of Dec 31 prior year) / Distribution Period

    Args:
        account_balance: Traditional IRA/401k balance at end of prior year
        age: Age during the distribution year
        birth_year: Year of birth (affects RMD start age)

    Returns:
        RMDCalculation with amount and details
    """
    # Determine RMD start age based on birth year
    if birth_year >= 1960:
        start_age = RMD_START_AGE_1960_PLUS
    else:
        start_age = RMD_START_AGE

    is_required = age >= start_age

    if not is_required or account_balance <= 0:
        return RMDCalculation(
            age=age,
            account_balance=account_balance,
            distribution_period=0,
            rmd_amount=0,
            is_rmd_required=False
        )

    distribution_period = get_distribution_period(age)
    rmd_amount = account_balance / distribution_period

    return RMDCalculation(
        age=age,
        account_balance=account_balance,
        distribution_period=distribution_period,
        rmd_amount=rmd_amount,
        is_rmd_required=True
    )


def project_rmds(
    starting_balance: float,
    starting_age: int,
    ending_age: int,
    annual_return: float = 0.06,
    planned_withdrawals: Optional[List[float]] = None,
    birth_year: int = 1960
) -> List[RMDCalculation]:
    """
    Project RMDs over multiple years.

    Args:
        starting_balance: Initial traditional account balance
        starting_age: Age at start of projection
        ending_age: Age at end of projection
        annual_return: Expected annual return on remaining balance
        planned_withdrawals: List of planned annual withdrawals
        birth_year: Year of birth

    Returns:
        List of RMDCalculation for each year
    """
    results = []
    balance = starting_balance

    for i, age in enumerate(range(starting_age, ending_age + 1)):
        # Calculate RMD based on prior year-end balance
        rmd = calculate_rmd(balance, age, birth_year)
        results.append(rmd)

        # Determine actual withdrawal (max of RMD and planned)
        if planned_withdrawals and i < len(planned_withdrawals):
            actual_withdrawal = max(rmd.rmd_amount, planned_withdrawals[i])
        else:
            actual_withdrawal = rmd.rmd_amount

        # Update balance for next year
        balance = max(0, balance - actual_withdrawal)
        balance = balance * (1 + annual_return)

    return results


def check_rmd_warnings(
    traditional_balance_at_retirement: float,
    retirement_age: int,
    life_expectancy: int,
    target_income_today: float,
    inflation_rate: float = 0.03,
    annual_return: float = 0.06,
    birth_year: int = 1960
) -> List[RMDWarning]:
    """
    Check for years where RMDs exceed target withdrawal.

    This identifies potential tax issues where you're forced to withdraw
    (and pay taxes on) more than you actually need to spend.

    Args:
        traditional_balance_at_retirement: Traditional account balance at retirement
        retirement_age: Age at retirement
        life_expectancy: Expected age at death
        target_income_today: Target annual income in today's dollars
        inflation_rate: Annual inflation rate
        annual_return: Expected return on remaining balance
        birth_year: Year of birth

    Returns:
        List of RMDWarning for years with excess RMDs
    """
    warnings = []
    balance = traditional_balance_at_retirement

    # Grow balance from retirement to RMD start age
    rmd_start = RMD_START_AGE_1960_PLUS if birth_year >= 1960 else RMD_START_AGE
    years_to_rmd = max(0, rmd_start - retirement_age)

    # Simple projection: assume withdrawals roughly match target income
    for year in range(years_to_rmd):
        withdrawal = target_income_today * ((1 + inflation_rate) ** year)
        balance = max(0, balance - withdrawal) * (1 + annual_return)

    # Now check RMD years
    for age in range(max(retirement_age, rmd_start), life_expectancy + 1):
        years_from_retirement = age - retirement_age
        target_nominal = target_income_today * ((1 + inflation_rate) ** years_from_retirement)

        rmd = calculate_rmd(balance, age, birth_year)

        if rmd.is_rmd_required and rmd.rmd_amount > target_nominal:
            excess = rmd.rmd_amount - target_nominal
            warnings.append(RMDWarning(
                age=age,
                rmd_amount=rmd.rmd_amount,
                target_withdrawal=target_nominal,
                excess_amount=excess,
                message=f"At age {age}, RMD (${rmd.rmd_amount:,.0f}) exceeds target "
                        f"withdrawal (${target_nominal:,.0f}) by ${excess:,.0f}. "
                        f"This may push you into a higher tax bracket."
            ))

        # Update balance
        actual_withdrawal = max(rmd.rmd_amount, target_nominal)
        balance = max(0, balance - actual_withdrawal) * (1 + annual_return)

    return warnings


def calculate_rmd_tax_impact(
    rmd_amount: float,
    other_income: float,
    social_security: float,
    filing_status: str = "single",
    age: int = 75
) -> Dict:
    """
    Calculate the tax impact of an RMD.

    Args:
        rmd_amount: Required minimum distribution amount
        other_income: Other taxable income
        social_security: Social Security income
        filing_status: Tax filing status
        age: Current age

    Returns:
        Dict with tax impact details
    """
    # Import here to avoid circular dependency
    from .taxes import estimate_retirement_taxes

    # Tax with RMD
    with_rmd = estimate_retirement_taxes(
        traditional_withdrawal=rmd_amount,
        roth_withdrawal=0,
        taxable_withdrawal=0,
        social_security=social_security,
        other_income=other_income,
        filing_status=filing_status,
        age=age
    )

    # Tax without RMD (if it weren't required)
    without_rmd = estimate_retirement_taxes(
        traditional_withdrawal=0,
        roth_withdrawal=0,
        taxable_withdrawal=0,
        social_security=social_security,
        other_income=other_income,
        filing_status=filing_status,
        age=age
    )

    return {
        'rmd_amount': rmd_amount,
        'tax_on_rmd': with_rmd.federal_tax - without_rmd.federal_tax,
        'marginal_rate': with_rmd.marginal_rate,
        'effective_rate': with_rmd.effective_rate,
        'total_tax': with_rmd.federal_tax
    }


def suggest_roth_conversion_amount(
    traditional_balance: float,
    current_age: int,
    retirement_age: int,
    target_tax_bracket: float = 0.22,
    current_income: float = 0,
    filing_status: str = "single"
) -> Dict:
    """
    Suggest annual Roth conversion amount to minimize future RMDs.

    The idea: Convert some traditional IRA to Roth each year before retirement,
    staying within a target tax bracket, to reduce future RMD amounts.

    Args:
        traditional_balance: Current traditional IRA/401k balance
        current_age: Current age
        retirement_age: Planned retirement age
        target_tax_bracket: Maximum marginal rate willing to pay
        current_income: Current taxable income
        filing_status: Tax filing status

    Returns:
        Dict with conversion suggestion
    """
    from .taxes import TAX_BRACKETS_2024_SINGLE, TAX_BRACKETS_2024_MARRIED, \
        STANDARD_DEDUCTION_SINGLE, STANDARD_DEDUCTION_MARRIED

    brackets = (TAX_BRACKETS_2024_MARRIED if filing_status == "married"
                else TAX_BRACKETS_2024_SINGLE)
    deduction = (STANDARD_DEDUCTION_MARRIED if filing_status == "married"
                 else STANDARD_DEDUCTION_SINGLE)

    # Find the top of the target bracket
    bracket_ceiling = 0
    for ceiling, rate in brackets:
        if rate <= target_tax_bracket:
            bracket_ceiling = ceiling
        else:
            break

    # How much room in the target bracket?
    taxable_income = max(0, current_income - deduction)
    room_in_bracket = max(0, bracket_ceiling - taxable_income)

    years_to_retirement = retirement_age - current_age

    # If converting `room_in_bracket` per year, how much can we convert total?
    total_convertible = room_in_bracket * years_to_retirement

    return {
        'suggested_annual_conversion': room_in_bracket,
        'years_until_retirement': years_to_retirement,
        'total_convertible': min(total_convertible, traditional_balance),
        'remaining_traditional': max(0, traditional_balance - total_convertible),
        'target_bracket': f"{int(target_tax_bracket * 100)}%",
        'rationale': f"Converting ${room_in_bracket:,.0f}/year fills the "
                     f"{int(target_tax_bracket * 100)}% bracket without exceeding it."
    }
