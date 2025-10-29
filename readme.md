# NIFTY Index Price Forecaster

This project fetches 5 years of historical data for the NIFTY 50 (`^NSEI`) and NIFTY BANK (`^NSEBANK`) indices, preprocesses the data, and generates short-term and long-term price projections.

## How to Run

1.  **Clone the repository (or save the files):**

    ```bash
    git clone [your-repo-url]
    cd nifty_forecast
    ```

2.  **Create a virtual environment and install dependencies:**

    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: .\venv\Scripts\activate
    pip install -r requirements.txt
    ```

3.  **Run the script:**

    ```bash
    python run_forecast.py
    ```

4.  **Check the outputs:**
    All outputs (CSV files, PNG plots, and the final `forecast_report.md`) will be saved in the `reports/` directory.

## Libraries Used

- **`yfinance`**: This library was chosen because it is the most popular, free, and straightforward API for downloading historical market data from Yahoo Finance.
  - **Caveat:** It relies on public, unofficial Yahoo APIs, which can sometimes be unstable or change, potentially breaking the script. It is also subject to rate limiting.
- **`pandas`**: Used for all data manipulation, time-series resampling, and preprocessing.
- **`prophet` (by Facebook)**: Used for the short-term forecast. It was chosen because it is robust to missing data, handles daily seasonality well, and produces reliable prediction intervals with minimal tuning.
- **`numpy`**: Used for the numerical computations in the Monte Carlo simulation.
- **`matplotlib`**: Used for generating and saving all plots.

## Model Summary

1.  **Short-Term (1-3 Months):**

    - **Model:** `ExponentialSmoothing` (ETS) from the `statsmodels` library.
    - **Rationale:** This is a robust and classic statistical time-series model that decomposes the data into Error, Trend, and Seasonality. It's stable, pure-Python (unlike Prophet, which had environment errors), and excellent for creating a baseline forecast with a clear trend and yearly seasonal component.

2.  **Long-Term (1-3 Years):**
    - **Model:** `Monte Carlo Simulation` (Geometric Brownian Motion)
    - **Rationale:** Standard time-series models (like ETS) are unreliable for long-term forecasts. A Monte Carlo simulation is a more honest approach. It doesn't _predict_ the future; it simulates thousands of _potential futures_ based on the market's historical volatility and average return. This provides a probabilistic set of scenarios (Optimistic, Base, Pessimistic).
