# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Retirement Planner

This creates a standalone Windows executable that bundles:
- Python runtime
- Streamlit and all dependencies
- The retirement planner application code

To build: pyinstaller RetirementPlanner.spec
"""

import sys
import os
from pathlib import Path

# Get the path to streamlit package for collecting data files
import streamlit
import plotly

streamlit_path = Path(streamlit.__file__).parent
plotly_path = Path(plotly.__file__).parent

block_cipher = None

# Analysis - gather all dependencies
a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=[
        # Include the main app and calculations module
        ('app.py', '.'),
        ('calculations', 'calculations'),

        # Include Streamlit's static files (required for the web UI)
        (str(streamlit_path / 'static'), 'streamlit/static'),
        (str(streamlit_path / 'runtime'), 'streamlit/runtime'),

        # Include Plotly templates
        (str(plotly_path / 'package_data'), 'plotly/package_data'),
    ],
    hiddenimports=[
        # Streamlit and its dependencies
        'streamlit',
        'streamlit.web.cli',
        'streamlit.runtime.scriptrunner',
        'streamlit.runtime.scriptrunner.magic_funcs',
        'streamlit.runtime.scriptrunner.script_runner',

        # Web server components
        'tornado',
        'tornado.web',
        'tornado.routing',
        'tornado.websocket',

        # Data processing
        'pandas',
        'pandas._libs.tslibs.base',
        'numpy',
        'numpy.core._methods',
        'numpy.lib.format',

        # Plotting
        'plotly',
        'plotly.express',
        'plotly.graph_objects',
        'plotly.subplots',

        # Excel export
        'openpyxl',
        'openpyxl.styles',
        'openpyxl.utils',
        'openpyxl.chart',

        # Other dependencies
        'PIL',
        'PIL.Image',
        'altair',
        'pyarrow',
        'packaging',
        'packaging.version',
        'packaging.specifiers',
        'packaging.requirements',
        'importlib_metadata',
        'validators',
        'toml',
        'click',
        'rich',
        'watchdog',
        'gitpython',
        'pydeck',
        'typing_extensions',

        # Our calculation modules
        'calculations',
        'calculations.projections',
        'calculations.inflation',
        'calculations.montecarlo',
        'calculations.taxes',
        'calculations.rmd',
        'calculations.sensitivity',
        'calculations.scenarios',
        'calculations.export',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude unnecessary large packages
        'matplotlib',
        'scipy',
        'sklearn',
        'tensorflow',
        'torch',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Create the PYZ archive
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Create the executable
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='RetirementPlanner',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,  # Compress with UPX if available
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Show console window (helpful for seeing startup messages)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Add icon path here if you have one: icon='icon.ico'
)
