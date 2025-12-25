"""
Export functionality for retirement planning data.

Supports exporting to Excel (with multiple sheets) and CSV formats.
"""

import io
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
import pandas as pd

# openpyxl is required for Excel export
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils.dataframe import dataframe_to_rows
    from openpyxl.chart import LineChart, BarChart, Reference
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False


def export_to_excel(
    projection_df: pd.DataFrame,
    inputs: Dict,
    summary_metrics: Dict,
    monte_carlo_results: Optional[Dict] = None,
    tax_projection: Optional[List[Dict]] = None,
    sensitivity_results: Optional[pd.DataFrame] = None,
    filename: str = None
) -> io.BytesIO:
    """
    Export retirement plan to Excel with multiple sheets.

    Creates an Excel workbook with:
    - Summary sheet with key metrics
    - Year-by-year projection
    - Monte Carlo results (if available)
    - Tax projection (if available)
    - Sensitivity analysis (if available)
    - Inputs sheet with all parameters

    Args:
        projection_df: Year-by-year projection DataFrame
        inputs: Dictionary of all input parameters
        summary_metrics: Key summary metrics
        monte_carlo_results: Monte Carlo simulation results
        tax_projection: Tax projection by year
        sensitivity_results: Sensitivity analysis DataFrame
        filename: Optional filename (not used, returns BytesIO)

    Returns:
        BytesIO object containing Excel file
    """
    if not EXCEL_AVAILABLE:
        raise ImportError("openpyxl is required for Excel export. Install with: pip install openpyxl")

    output = io.BytesIO()

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        # ========== Summary Sheet ==========
        summary_data = []
        summary_data.append(['RETIREMENT PLAN SUMMARY', ''])
        summary_data.append(['Generated', datetime.now().strftime('%Y-%m-%d %H:%M')])
        summary_data.append(['', ''])

        summary_data.append(['KEY METRICS', ''])
        for key, value in summary_metrics.items():
            if isinstance(value, float):
                if 'rate' in key.lower() or 'percent' in key.lower():
                    formatted = f"{value*100:.1f}%"
                elif value > 1000:
                    formatted = f"${value:,.0f}"
                else:
                    formatted = f"{value:.2f}"
            else:
                formatted = str(value)
            summary_data.append([key.replace('_', ' ').title(), formatted])

        summary_df = pd.DataFrame(summary_data, columns=['Metric', 'Value'])
        summary_df.to_excel(writer, sheet_name='Summary', index=False)

        # ========== Projection Sheet ==========
        # Format the projection dataframe
        proj_display = projection_df.copy()
        proj_display.columns = [col.replace('_', ' ').title() for col in proj_display.columns]
        proj_display.to_excel(writer, sheet_name='Year-by-Year Projection', index=False)

        # ========== Monte Carlo Sheet ==========
        if monte_carlo_results:
            mc_data = []
            mc_data.append(['MONTE CARLO SIMULATION RESULTS', ''])
            mc_data.append(['', ''])
            mc_data.append(['Success Rate', f"{monte_carlo_results.get('success_rate', 0)*100:.1f}%"])
            mc_data.append(['Number of Simulations', monte_carlo_results.get('num_simulations', 'N/A')])
            mc_data.append(['', ''])
            mc_data.append(['Portfolio Outcomes', ''])
            mc_data.append(['Median Final Portfolio', f"${monte_carlo_results.get('median_final', 0):,.0f}"])
            mc_data.append(['10th Percentile', f"${monte_carlo_results.get('percentile_10', 0):,.0f}"])
            mc_data.append(['90th Percentile', f"${monte_carlo_results.get('percentile_90', 0):,.0f}"])

            mc_df = pd.DataFrame(mc_data, columns=['Metric', 'Value'])
            mc_df.to_excel(writer, sheet_name='Monte Carlo Results', index=False)

            # Add percentile paths if available
            if 'percentile_paths' in monte_carlo_results:
                paths_df = pd.DataFrame(monte_carlo_results['percentile_paths'])
                paths_df.to_excel(writer, sheet_name='MC Percentile Paths', index=False)

        # ========== Tax Projection Sheet ==========
        if tax_projection:
            tax_df = pd.DataFrame(tax_projection)
            tax_df.columns = [col.replace('_', ' ').title() for col in tax_df.columns]
            tax_df.to_excel(writer, sheet_name='Tax Projection', index=False)

        # ========== Sensitivity Analysis Sheet ==========
        if sensitivity_results is not None and not sensitivity_results.empty:
            sensitivity_results.to_excel(writer, sheet_name='Sensitivity Analysis', index=False)

        # ========== Inputs Sheet ==========
        inputs_data = []
        inputs_data.append(['INPUT PARAMETERS', ''])
        inputs_data.append(['', ''])

        def flatten_dict(d, parent_key=''):
            items = []
            for k, v in d.items():
                new_key = f"{parent_key}.{k}" if parent_key else k
                if isinstance(v, dict):
                    items.extend(flatten_dict(v, new_key))
                else:
                    items.append((new_key, v))
            return items

        for key, value in flatten_dict(inputs):
            if isinstance(value, float):
                if value < 1 and value > 0:
                    formatted = f"{value*100:.1f}%"
                elif value > 1000:
                    formatted = f"${value:,.0f}"
                else:
                    formatted = f"{value:.2f}"
            else:
                formatted = str(value)
            inputs_data.append([key.replace('_', ' ').title(), formatted])

        inputs_df = pd.DataFrame(inputs_data, columns=['Parameter', 'Value'])
        inputs_df.to_excel(writer, sheet_name='Inputs', index=False)

    output.seek(0)
    return output


def export_to_csv_zip(
    projection_df: pd.DataFrame,
    inputs: Dict,
    summary_metrics: Dict,
    monte_carlo_results: Optional[Dict] = None,
    tax_projection: Optional[List[Dict]] = None
) -> io.BytesIO:
    """
    Export retirement plan to a ZIP file containing multiple CSVs.

    Args:
        projection_df: Year-by-year projection
        inputs: Input parameters
        summary_metrics: Summary metrics
        monte_carlo_results: Monte Carlo results
        tax_projection: Tax projection

    Returns:
        BytesIO object containing ZIP file
    """
    import zipfile

    output = io.BytesIO()

    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Projection CSV
        proj_csv = projection_df.to_csv(index=False)
        zf.writestr('projection.csv', proj_csv)

        # Summary CSV
        summary_rows = [[k, v] for k, v in summary_metrics.items()]
        summary_df = pd.DataFrame(summary_rows, columns=['Metric', 'Value'])
        zf.writestr('summary.csv', summary_df.to_csv(index=False))

        # Inputs JSON
        zf.writestr('inputs.json', json.dumps(inputs, indent=2))

        # Monte Carlo CSV (if available)
        if monte_carlo_results:
            mc_rows = [[k, v] for k, v in monte_carlo_results.items()
                       if not isinstance(v, (list, dict))]
            mc_df = pd.DataFrame(mc_rows, columns=['Metric', 'Value'])
            zf.writestr('monte_carlo.csv', mc_df.to_csv(index=False))

        # Tax projection CSV (if available)
        if tax_projection:
            tax_df = pd.DataFrame(tax_projection)
            zf.writestr('tax_projection.csv', tax_df.to_csv(index=False))

    output.seek(0)
    return output


def format_projection_for_display(projection_df: pd.DataFrame) -> pd.DataFrame:
    """
    Format projection DataFrame for display with currency formatting.

    Args:
        projection_df: Raw projection DataFrame

    Returns:
        Formatted DataFrame suitable for display
    """
    display_df = projection_df.copy()

    currency_columns = [
        'portfolio_start', 'contributions', 'growth', 'withdrawal_nominal',
        'withdrawal_today', 'social_security', 'net_withdrawal', 'portfolio_end',
        'federal_tax', 'after_tax_income'
    ]

    for col in currency_columns:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(lambda x: f"${x:,.0f}" if pd.notnull(x) else "")

    percentage_columns = ['effective_rate', 'marginal_rate']
    for col in percentage_columns:
        if col in display_df.columns:
            display_df[col] = display_df[col].apply(lambda x: f"{x*100:.1f}%" if pd.notnull(x) else "")

    # Rename columns for display
    column_renames = {
        'portfolio_start': 'Portfolio Start',
        'contributions': 'Contributions',
        'growth': 'Growth',
        'withdrawal_nominal': 'Withdrawal (Nominal)',
        'withdrawal_today': 'Withdrawal (Today\'s $)',
        'social_security': 'Social Security',
        'net_withdrawal': 'Net from Portfolio',
        'portfolio_end': 'Portfolio End',
        'federal_tax': 'Federal Tax',
        'effective_rate': 'Effective Rate',
        'after_tax_income': 'After-Tax Income'
    }

    display_df = display_df.rename(columns=column_renames)

    return display_df


def create_inputs_summary(inputs: Dict) -> str:
    """
    Create a human-readable text summary of inputs.

    Args:
        inputs: Dictionary of input parameters

    Returns:
        Formatted text string
    """
    lines = []
    lines.append("=" * 50)
    lines.append("RETIREMENT PLAN INPUTS")
    lines.append("=" * 50)
    lines.append("")

    sections = {
        'Personal Information': [
            ('current_age', 'Current Age'),
            ('retirement_age', 'Retirement Age'),
            ('life_expectancy', 'Life Expectancy'),
            ('current_income', 'Current Income'),
        ],
        'Current Savings': [
            ('balance_401k', '401(k) Balance'),
            ('balance_ira', 'Traditional IRA'),
            ('balance_roth', 'Roth IRA/401(k)'),
            ('balance_brokerage', 'Brokerage'),
            ('balance_cash', 'Cash Savings'),
            ('balance_home', 'Home Equity'),
        ],
        'Annual Contributions': [
            ('contrib_401k', '401(k) Contribution'),
            ('contrib_ira', 'IRA Contribution'),
            ('contrib_roth', 'Roth Contribution'),
            ('contrib_brokerage', 'Brokerage Contribution'),
        ],
        'Retirement Goals': [
            ('target_income_today', 'Target Income (Today\'s $)'),
            ('ss_monthly', 'Social Security (Monthly)'),
            ('ss_start_age', 'SS Start Age'),
        ],
        'Assumptions': [
            ('inflation_rate', 'Inflation Rate'),
            ('pre_retirement_return', 'Pre-Retirement Return'),
            ('post_retirement_return', 'Post-Retirement Return'),
        ]
    }

    def get_nested(d, key):
        """Get value from nested dict using dot notation."""
        keys = key.split('.')
        value = d
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, None)
            else:
                return None
        return value

    for section, fields in sections.items():
        lines.append(f"\n{section}")
        lines.append("-" * len(section))

        for key, label in fields:
            value = get_nested(inputs, key)
            if value is None:
                # Try without nesting
                value = inputs.get(key)

            if value is not None:
                if isinstance(value, float):
                    if value < 1:
                        formatted = f"{value*100:.1f}%"
                    elif value > 1000:
                        formatted = f"${value:,.0f}"
                    else:
                        formatted = f"{value:.2f}"
                else:
                    formatted = str(value)
                lines.append(f"  {label}: {formatted}")

    lines.append("")
    lines.append("=" * 50)

    return "\n".join(lines)
