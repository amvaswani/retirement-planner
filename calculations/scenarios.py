"""
Scenario management for retirement planning.

This module handles saving, loading, and comparing multiple retirement scenarios.
"""

import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field
from datetime import datetime
import hashlib


@dataclass
class ScenarioInputs:
    """All inputs for a retirement scenario."""
    # Personal info
    current_age: int = 40
    retirement_age: int = 65
    life_expectancy: int = 90
    current_income: float = 100_000
    salary_growth_rate: float = 0.03

    # Account balances
    balance_401k: float = 150_000
    balance_ira: float = 25_000
    balance_roth: float = 25_000
    balance_brokerage: float = 0
    balance_cash: float = 0
    balance_home: float = 0
    balance_other: float = 0
    include_home: bool = False

    # Contributions
    contrib_401k: float = 15_000
    employer_match_pct: float = 0.04
    employer_match_cap: float = 8_000
    contrib_ira: float = 0
    contrib_roth: float = 7_000
    contrib_brokerage: float = 0

    # Retirement goals
    target_income_today: float = 70_000
    ss_monthly: float = 2_500
    ss_start_age: int = 67

    # Assumptions
    inflation_rate: float = 0.03
    pre_retirement_return: float = 0.08
    post_retirement_return: float = 0.06

    # Tax info
    filing_status: str = "single"

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> 'ScenarioInputs':
        """Create from dictionary."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ScenarioResults:
    """Results calculated for a scenario."""
    portfolio_at_retirement: float = 0
    final_portfolio: float = 0
    success_rate: float = 0  # From Monte Carlo
    money_lasts: bool = False
    implied_withdrawal_rate: float = 0
    total_contributions: float = 0
    total_growth: float = 0
    years_until_depletion: Optional[int] = None


@dataclass
class Scenario:
    """A complete retirement scenario with inputs and results."""
    name: str
    inputs: ScenarioInputs
    results: Optional[ScenarioResults] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    notes: str = ""

    def get_id(self) -> str:
        """Generate unique ID based on inputs."""
        input_str = json.dumps(self.inputs.to_dict(), sort_keys=True)
        return hashlib.md5(input_str.encode()).hexdigest()[:8]


class ScenarioManager:
    """Manages multiple retirement scenarios."""

    def __init__(self, max_scenarios: int = 5):
        self.scenarios: Dict[str, Scenario] = {}
        self.max_scenarios = max_scenarios

    def add_scenario(self, scenario: Scenario) -> str:
        """Add a new scenario."""
        if len(self.scenarios) >= self.max_scenarios:
            # Remove oldest scenario
            oldest = min(self.scenarios.values(), key=lambda s: s.created_at)
            del self.scenarios[oldest.name]

        self.scenarios[scenario.name] = scenario
        return scenario.name

    def remove_scenario(self, name: str) -> bool:
        """Remove a scenario by name."""
        if name in self.scenarios:
            del self.scenarios[name]
            return True
        return False

    def get_scenario(self, name: str) -> Optional[Scenario]:
        """Get a scenario by name."""
        return self.scenarios.get(name)

    def list_scenarios(self) -> List[str]:
        """List all scenario names."""
        return list(self.scenarios.keys())

    def compare_scenarios(self, names: List[str] = None) -> Dict:
        """
        Compare multiple scenarios side by side.

        Args:
            names: List of scenario names to compare (default: all)

        Returns:
            Dict with comparison data
        """
        if names is None:
            names = list(self.scenarios.keys())

        comparison = {
            'scenarios': [],
            'metrics': {}
        }

        for name in names:
            scenario = self.scenarios.get(name)
            if scenario is None:
                continue

            scenario_data = {
                'name': name,
                'inputs': scenario.inputs.to_dict(),
                'results': asdict(scenario.results) if scenario.results else None
            }
            comparison['scenarios'].append(scenario_data)

        # Calculate comparison metrics
        if len(comparison['scenarios']) >= 2:
            metrics = [
                'success_rate',
                'portfolio_at_retirement',
                'final_portfolio',
                'implied_withdrawal_rate'
            ]

            for metric in metrics:
                values = []
                for s in comparison['scenarios']:
                    if s['results']:
                        values.append({
                            'name': s['name'],
                            'value': s['results'].get(metric, 0)
                        })
                comparison['metrics'][metric] = values

        return comparison

    def to_json(self) -> str:
        """Export all scenarios to JSON."""
        export_data = {}
        for name, scenario in self.scenarios.items():
            export_data[name] = {
                'name': scenario.name,
                'inputs': scenario.inputs.to_dict(),
                'results': asdict(scenario.results) if scenario.results else None,
                'created_at': scenario.created_at,
                'notes': scenario.notes
            }
        return json.dumps(export_data, indent=2)

    def from_json(self, json_str: str) -> int:
        """Import scenarios from JSON. Returns number imported."""
        data = json.loads(json_str)
        count = 0

        for name, scenario_data in data.items():
            inputs = ScenarioInputs.from_dict(scenario_data['inputs'])
            results = None
            if scenario_data.get('results'):
                results = ScenarioResults(**scenario_data['results'])

            scenario = Scenario(
                name=scenario_data['name'],
                inputs=inputs,
                results=results,
                created_at=scenario_data.get('created_at', datetime.now().isoformat()),
                notes=scenario_data.get('notes', '')
            )
            self.scenarios[name] = scenario
            count += 1

        return count


def create_comparison_table(scenarios: List[Scenario]) -> List[Dict]:
    """
    Create a comparison table for multiple scenarios.

    Returns list of dicts suitable for DataFrame display.
    """
    rows = []

    # Define metrics to compare
    metrics = [
        ('Current Age', lambda s: s.inputs.current_age, ''),
        ('Retirement Age', lambda s: s.inputs.retirement_age, ''),
        ('Life Expectancy', lambda s: s.inputs.life_expectancy, ''),
        ('Current Savings', lambda s: sum([
            s.inputs.balance_401k, s.inputs.balance_ira, s.inputs.balance_roth,
            s.inputs.balance_brokerage, s.inputs.balance_cash, s.inputs.balance_other,
            s.inputs.balance_home if s.inputs.include_home else 0
        ]), '$'),
        ('Annual Contributions', lambda s: (
            s.inputs.contrib_401k +
            min(s.inputs.contrib_401k * s.inputs.employer_match_pct, s.inputs.employer_match_cap) +
            s.inputs.contrib_ira + s.inputs.contrib_roth + s.inputs.contrib_brokerage
        ), '$'),
        ('Target Income', lambda s: s.inputs.target_income_today, '$'),
        ('Social Security', lambda s: s.inputs.ss_monthly * 12, '$'),
        ('Inflation Rate', lambda s: s.inputs.inflation_rate, '%'),
        ('Pre-Ret Return', lambda s: s.inputs.pre_retirement_return, '%'),
        ('Post-Ret Return', lambda s: s.inputs.post_retirement_return, '%'),
        ('Portfolio at Retirement', lambda s: s.results.portfolio_at_retirement if s.results else 0, '$'),
        ('Success Rate', lambda s: s.results.success_rate if s.results else 0, '%'),
        ('Final Portfolio', lambda s: s.results.final_portfolio if s.results else 0, '$'),
        ('Withdrawal Rate', lambda s: s.results.implied_withdrawal_rate if s.results else 0, '%'),
    ]

    for metric_name, getter, fmt in metrics:
        row = {'Metric': metric_name}
        for scenario in scenarios:
            value = getter(scenario)
            if fmt == '$':
                row[scenario.name] = f"${value:,.0f}"
            elif fmt == '%':
                row[scenario.name] = f"{value*100:.1f}%"
            else:
                row[scenario.name] = str(value)
        rows.append(row)

    return rows


def suggest_scenario_variations(base_scenario: Scenario) -> List[Dict]:
    """
    Suggest interesting scenario variations to try.

    Args:
        base_scenario: The current scenario

    Returns:
        List of suggested variations with names and changes
    """
    suggestions = []
    inputs = base_scenario.inputs

    # Retire earlier
    if inputs.retirement_age > inputs.current_age + 5:
        suggestions.append({
            'name': 'Early Retirement',
            'changes': {
                'retirement_age': inputs.retirement_age - 3,
            },
            'description': 'What if you retire 3 years earlier?'
        })

    # Retire later
    suggestions.append({
        'name': 'Work Longer',
        'changes': {
            'retirement_age': inputs.retirement_age + 2,
        },
        'description': 'What if you work 2 more years?'
    })

    # Increase savings
    suggestions.append({
        'name': 'Aggressive Saver',
        'changes': {
            'contrib_401k': inputs.contrib_401k * 1.25,
            'contrib_brokerage': inputs.contrib_brokerage + 5000
        },
        'description': 'What if you save 25% more?'
    })

    # Lower spending
    suggestions.append({
        'name': 'Frugal Retirement',
        'changes': {
            'target_income_today': inputs.target_income_today * 0.85
        },
        'description': 'What if you spend 15% less in retirement?'
    })

    # Conservative returns
    suggestions.append({
        'name': 'Conservative Growth',
        'changes': {
            'pre_retirement_return': inputs.pre_retirement_return - 0.02,
            'post_retirement_return': inputs.post_retirement_return - 0.02
        },
        'description': 'What if returns are 2% lower than expected?'
    })

    # Delay Social Security
    if inputs.ss_start_age < 70:
        suggestions.append({
            'name': 'Delay SS to 70',
            'changes': {
                'ss_start_age': 70
            },
            'description': 'What if you delay Social Security to age 70?'
        })

    return suggestions
