# IMPOPRTS
import yfinance as yf
import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import matplotlib.pyplot as plt
import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.simplefilter(action='ignore', category=UserWarning) 
pd.options.mode.chained_assignment = None

# 2. GLOBAL CONSTANTS
TICKERS = ['^NSEI', '^NSEBANK']
END_DATE = datetime.now()
START_DATE = END_DATE - timedelta(days=5*365)
DATA_PATH = 'data_raw'
REPORTS_PATH = 'reports'

# 3. FUNCTION DEFINITIONS

def fetch_data():
    """
    Connects to yfinance API to download data.
    Saves raw data to CSV.
    """
    os.makedirs(DATA_PATH, exist_ok=True)
    print("Module: fetch_data -> Starting raw data download...")
    for ticker in TICKERS:
        print(f"Fetching {ticker}...")
        try:
            data = yf.download(ticker, start=START_DATE, end=END_DATE, interval="1d", timeout=30)
            if data.empty:
                print(f"Warning: No data fetched for {ticker}. Skipping.")
                continue
            data.to_csv(os.path.join(DATA_PATH, f"{ticker}_raw.csv"))
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
    print("Module: fetch_data -> Data fetching complete.")

def preprocess_data(ticker):
    """
    Loads raw CSV, cleans, handles NaNs, and prepares for modeling.
    This function is robust against messy data.
    """
    filepath = os.path.join(DATA_PATH, f"{ticker}_raw.csv")
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}. Cannot preprocess.")
        return None

    df = pd.read_csv(filepath, index_col=0)
    
    if df.empty:
        print(f"Data file for {ticker} is empty. Skipping.")
        return None

    # DATE CLEANING
    df.index = pd.to_datetime(df.index, errors='coerce')
    df = df[pd.notnull(df.index)]
    df = df[~df.index.duplicated(keep='last')]
    df = df.sort_index()
    
    if df.empty:
        print(f"Data for {ticker} is empty after date cleaning. Skipping.")
        return None


    df['Close'] = pd.to_numeric(df['Close'], errors='coerce')
    df = df.dropna(subset=['Close'])
    
    df = df.resample('1D').ffill()
    df = df.dropna() 
    
    df_proc = df[['Close']].copy()
    
    if df_proc.empty:
        print(f"No valid data after preprocessing for {ticker}.")
        return None
        
    return df_proc

def generate_short_term_forecast(df, ticker, n_simulations=1000, forecast_steps=90):
    """
    Generates a 1-3 month forecast using an ETS model
    (Exponential Smoothing) and simulation to create
    a 95% prediction interval.
    """
    print(f"Module: short_term_forecast -> Generating (ETS) for {ticker}...")
    
    model = ExponentialSmoothing(
        df['Close'],
        trend='add',
        seasonal='mul',
        seasonal_periods=365,
        damped_trend=True
    )
    
    fit = model.fit()
    

    
    #  Simulate future paths
    simulations = fit.simulate(
        nsimulations=n_simulations,
        anchor="end",
        repetitions=forecast_steps  
    )
    
    # Calculate percentiles
    # The shape is (nsimulations, repetitions), e.g., (1000, 90).
    # We must take the percentile along AXIS 0.
    lower_band = np.percentile(simulations, 2.5, axis=0)  
    upper_band = np.percentile(simulations, 97.5, axis=0) 
    point_forecast = np.percentile(simulations, 50, axis=0) 
    

    # Create a date index for our forecast
    forecast_index = pd.date_range(
        start=df.index[-1] + pd.Timedelta(days=1),
        periods=forecast_steps
    )

    plt.figure(figsize=(12, 7))
    plt.plot(df.index[-365:], df['Close'][-365:], label='Observed (Last 1Y)')
    # This plot will now work: (90,) vs (90,)
    plt.plot(forecast_index, point_forecast, label='Point Forecast (Median)', linestyle='--')
    
    plt.fill_between(
        forecast_index,
        lower_band,
        upper_band,
        color='gray',
        alpha=0.3,
        label='95% Prediction Band'
    )
    
    plt.title(f"{ticker} - Short-Term ETS Forecast (90 Days)")
    plt.xlabel("Date")
    plt.ylabel("Price")
    plt.legend()
    plt.grid(True, which='both', linestyle='--', linewidth=0.5)
    plt.savefig(os.path.join(REPORTS_PATH, f"{ticker}_short_term_forecast.png"))
    plt.close()
    
    #  REPORT GENERATION
    last_actual = df['Close'].iloc[-1]
    
    target_price = point_forecast[-1]
    target_lower = lower_band[-1]
    target_upper = upper_band[-1]
    
    if target_price > last_actual * 1.03:
        implication = "a bullish bias"
    elif target_price < last_actual * 0.97:
        implication = "a bearish bias"
    else:
        implication = "sideways with high volatility"

    report = r"""
### Short-Term (1-3 Month) Projection: {ticker}
* **Model Used:** Exponential Smoothing (ETS) with Simulation
* **Methodology:** The model was trained on 5 years of daily closing prices. A simulation of {n_simulations} paths was run to generate a probabilistic forecast.
* **90-Day Forecast:**
    * **Point Forecast (Median):** {target_price:,.2f}
    * **95% Prediction Band:** {target_lower:,.2f} - {target_upper:,.2f}
* **Trading/Holding Implication:** The model suggests **{implication}** over the next 3 months.
""".format(
    ticker=ticker,
    n_simulations=n_simulations,
    target_price=target_price,
    target_lower=target_lower,
    target_upper=target_upper,
    implication=implication
)
    
    return report

def generate_long_term_forecast(df, ticker, years=2, simulations=1000):
    """
    Generates a 1-3 year projection using Monte Carlo simulation (GBM).
    """
    print(f"Module: long_term_forecast -> Generating (Monte Carlo) for {ticker}...")
    
    df_weekly = df['Close'].resample('W').last()
    log_returns = np.log(df_weekly / df_weekly.shift(1)).dropna()
    
    if log_returns.empty:
        print(f"Not enough weekly data for {ticker}. Skipping long-term.")
        return "  * **Long-Term Forecast:** Skipped (Insufficient weekly data).\n"

    mu = log_returns.mean()
    sigma = log_returns.std()
    
    dt = 1/52 
    n_steps = int(years * 52)
    last_price = df_weekly.iloc[-1]
    
    simulation_paths = np.zeros((n_steps, simulations))
    
    for i in range(simulations):
        price_path = np.zeros((n_steps))
        price_path[0] = last_price
        for t in range(1, n_steps):
            rand = np.random.standard_normal()
            price_path[t] = price_path[t-1] * np.exp((mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * rand)
        simulation_paths[:, i] = price_path

    #  Generate Plot 
    plt.figure(figsize=(12, 7))
    plt.plot(simulation_paths[:, :100], color='grey', alpha=0.1) 
    
    percentile_5 = np.percentile(simulation_paths, 5, axis=1)
    percentile_50 = np.percentile(simulation_paths, 50, axis=1) 
    percentile_95 = np.percentile(simulation_paths, 95, axis=1)
    
    dates = pd.date_range(start=df_weekly.index[-1], periods=n_steps, freq='W')
    
    plt.plot(dates, percentile_50, color='blue', label='Base Scenario (Median)')
    plt.plot(dates, percentile_5, color='red', label='Pessimistic Scenario (5th Pct)')
    plt.plot(dates, percentile_95, color='green', label='Optimistic Scenario (95th Pct)')
    
    plt.title(f"{ticker} - Long-Term ({years} Year) Monte Carlo Simulation")
    plt.ylabel("Price")
    plt.xlabel("Date")
    plt.legend()
    plt.savefig(os.path.join(REPORTS_PATH, f"{ticker}_long_term_forecast.png"))
    plt.close()

    # Generate Report Snippet 
    final_price_base = percentile_50[-1]
    annualized_return = ((final_price_base / last_price)**(1/years)) - 1
    
    report = r"""
### Long-Term (1-3 Year) Projection: {ticker}
* **Model Used:** Monte Carlo Simulation (Geometric Brownian Motion)
* **Methodology:** A simulation of {simulations:,} potential price paths was run for {years} years. The simulation is based on the mean (μ) and standard deviation (σ) of historical *weekly* log-returns from the past 5 years.
* **{years}-Year Scenario Bands:**
    * **Base (Median):** {base:,.2f}
    * **Optimistic (95th):** {opt:,.2f}
    * **Pessimistic (5th):** {pess:,.2f}
* **Annualized Expected Return (Base):** **{ret:.2%}**
""".format(
    ticker=ticker, simulations=simulations, years=years, 
    base=percentile_50[-1], opt=percentile_95[-1], pess=percentile_5[-1],
    ret=annualized_return
)
    return report

def get_evaluation_paragraph():
    """
    Returns the final static disclaimer and evaluation text.
    """
    return r



# 4. MAIN 

def main():
    """
    Main orchestrator function.
    Runs all steps in sequence: fetch, preprocess, model, and report.
    """
    os.makedirs(REPORTS_PATH, exist_ok=True)
    
    print("Clearing old data from data_raw/...")
    for ticker in TICKERS:
        filepath = os.path.join(DATA_PATH, f"{ticker}_raw.csv")
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception as e:
                print(f"Warning: Could not delete old file {filepath}. {e}")
            
    print("Starting data fetch...")
    fetch_data()
    
    final_report = f"# NIFTY Forecast Report\n"
    final_report += f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
    
    for ticker in TICKERS:
        print(f"\n--- Processing {ticker} ---")
        try:
            df_proc = preprocess_data(ticker)
            
            if df_proc is None:
                print(f"Skipping {ticker} due to lack of data.")
                final_report += f"--- \n## Analysis for {ticker}\n---\n"
                final_report += "**Failed to generate report: No data found after fetch/preprocessing.**\n\n"
                continue

            st_report = generate_short_term_forecast(df_proc, ticker)
            lt_report = generate_long_term_forecast(df_proc, ticker)
            
            final_report += f"--- \n## Analysis for {ticker}\n---\n"
            final_report += st_report
            final_report += lt_report
            final_report += "\n\n"
            
        except Exception as e:
            print(f"!!! FAILED to process {ticker}: {e}")
            final_report += f"--- \n## Analysis for {ticker}\n---\n"
            final_report += f"**Failed to generate report:** {e}\n\n"
            
    final_report += get_evaluation_paragraph()

    report_filename = os.path.join(REPORTS_PATH, 'forecast_report.md')
    try:
        with open(report_filename, 'w', encoding='utf-8') as f:
            f.write(final_report)
    except Exception as e:
        print(f"!!! FAILED to write report file: {e}")
        with open(report_filename, 'w') as f:
            f.write(final_report.encode('ascii', 'ignore').decode('ascii'))
        print("Wrote report with non-standard characters removed.")
        
    print(f"\n==========================================")
    print(f"All done! View your report at: {report_filename}")
    print(f"Plots and raw data are in {REPORTS_PATH}/ and {DATA_PATH}/")
    print(f"==========================================")

if __name__ == "__main__":
    main()