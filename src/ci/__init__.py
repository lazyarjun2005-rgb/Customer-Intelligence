"""Customer Intelligence -- modular customer analytics & churn platform.

Package layout::

    ci.config              shared paths, source definitions, constants
    ci.data.ingestion      download + verify raw theLook CSVs (immutable)
    ci.data.validation     data-quality checks over the raw data
    ci.data.warehouse      Parquet conversion + DuckDB warehouse build
    ci.analytics           SQL analytics layer
    ci.ml                  temporal churn dataset + models
    ci.dashboard           Streamlit + Plotly BI application

This is the cleaned public release: it contains only independently written
implementation. No third-party/starter source files are included.
"""

__version__ = "0.2.0"
