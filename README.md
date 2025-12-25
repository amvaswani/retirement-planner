# Retirement Planner

A comprehensive retirement planning web application built with Python and Streamlit. Plan your retirement with confidence using Monte Carlo simulations, tax modeling, and scenario comparison.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## Features

### Core Planning
- **Inflation-adjusted projections** - Enter target income in today's dollars, see nominal withdrawals
- **Multiple account types** - 401(k), IRA, Roth, brokerage, home equity
- **Social Security modeling** - Age-based benefit adjustments (62-70)
- **Employer match calculations** - Automatic contribution matching

### Monte Carlo Simulation
- **1,000-5,000 simulations** - Probability-based outcomes
- **Success rate calculation** - % chance your money lasts
- **Percentile bands** - 10th/25th/50th/75th/90th outcomes
- **Distribution histogram** - Visual spread of final portfolio values

### Tax Modeling
- **Federal tax brackets** - 2024 rates for single/married
- **Account-type taxation** - Traditional vs Roth vs taxable
- **RMD calculations** - Required Minimum Distributions at 73/75
- **Tax optimization tips** - Withdrawal order strategies

### Sensitivity Analysis
- **Tornado charts** - Which variables matter most
- **Breakeven scenarios** - What it takes to reach 90% success
- **Variable testing** - Returns, spending, retirement age, inflation

### Scenario Comparison
- **Save multiple plans** - Compare up to 5 scenarios
- **Side-by-side charts** - Visual comparison
- **Detailed metrics table** - All key numbers compared

### Export Options
- **Excel export** - Multi-sheet workbook with all data
- **CSV export** - Year-by-year projection
- **JSON save/load** - Preserve all inputs

## Quick Start

### Run Locally

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/retirement-planner.git
cd retirement-planner

# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app.py
```

Open http://localhost:8501 in your browser.

### Build Windows Executable

See [BUILD_INSTRUCTIONS.md](BUILD_INSTRUCTIONS.md) for creating a standalone .exe file.

## Project Structure

```
retirement-planner/
├── app.py                    # Main Streamlit application
├── requirements.txt          # Python dependencies
├── calculations/
│   ├── inflation.py          # Inflation adjustment functions
│   ├── projections.py        # Portfolio projection engine
│   ├── montecarlo.py         # Monte Carlo simulation
│   ├── taxes.py              # Federal tax calculations
│   ├── rmd.py                # Required Minimum Distributions
│   ├── sensitivity.py        # Sensitivity analysis
│   ├── scenarios.py          # Scenario management
│   └── export.py             # Excel/CSV export
├── launcher.py               # Windows exe launcher
├── RetirementPlanner.spec    # PyInstaller config
├── build_windows.bat         # Windows build script
└── BUILD_INSTRUCTIONS.md     # Build documentation
```

## Default Values

The app comes pre-loaded with sensible defaults:

| Parameter | Default |
|-----------|---------|
| Current Age | 40 |
| Retirement Age | 65 |
| Life Expectancy | 90 |
| Current Income | $100,000 |
| Total Savings | $200,000 |
| Target Retirement Income | $70,000/year (today's $) |
| Inflation Rate | 3% |
| Pre-retirement Return | 8% |
| Post-retirement Return | 6% |
| Social Security at 67 | $2,500/month |

## Screenshots

The app includes 5 main tabs:

1. **Overview** - Summary metrics, portfolio chart, cash flow
2. **Monte Carlo** - Success probability, distribution, percentile bands
3. **Taxes & RMDs** - Tax estimates, RMD projections
4. **Sensitivity** - Impact analysis, breakeven scenarios
5. **Scenarios** - Save and compare multiple plans

## Technology

- **[Streamlit](https://streamlit.io/)** - Web application framework
- **[Plotly](https://plotly.com/)** - Interactive charts
- **[Pandas](https://pandas.pydata.org/)** - Data manipulation
- **[NumPy](https://numpy.org/)** - Numerical computing
- **[OpenPyXL](https://openpyxl.readthedocs.io/)** - Excel export

## Disclaimer

This tool is for **educational purposes only** and does not constitute financial advice. Consult with a qualified financial advisor before making retirement decisions. Past performance does not guarantee future results. Tax calculations are estimates only.

## License

MIT License - feel free to use and modify for your own purposes.
