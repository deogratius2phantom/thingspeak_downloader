import os
import glob
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

# Paths
DATA_DIR = "/Users/okedideogratius/Desktop/Nairobi AirQloud data/downloaded_data_2025-08-19_00-00-00_to_2026-08-19_23-59-59"
ARTIFACTS_DIR = "/Users/okedideogratius/.gemini/antigravity/brain/63c56f19-9b44-420c-bdb1-307275bc021a"
os.makedirs(ARTIFACTS_DIR, exist_ok=True)

# Expected hours in a year (assuming standard year)
TOTAL_HOURS = 365 * 24

def analyze_device(filepath):
    device_name = os.path.basename(filepath).split('_')[1] if 'UNIT_ACTIVE' not in filepath else os.path.basename(filepath).split('_')[0]
    
    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return None

    if df.empty:
        return None

    # Parse timestamps
    df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce', utc=True)
    df = df.dropna(subset=['created_at'])
    if df.empty:
        return None

    df.set_index('created_at', inplace=True)
    df.sort_index(inplace=True)

    # 1. Uptime Calculation
    # Resample to hourly and count valid readings
    hourly_counts = df.resample('h').size()
    # A valid hour has at least 6 readings
    valid_hours = (hourly_counts >= 6).sum()
    uptime_percentage = (valid_hours / TOTAL_HOURS) * 100

    # 2. Sensor Correlation
    # Pearson correlation between Sensor 1 and Sensor 2 PM2.5
    s1_col = next((col for col in df.columns if 'Sensor1' in col.replace(' ', '') and 'PM2.5' in col), None)
    s2_col = next((col for col in df.columns if 'Sensor2' in col.replace(' ', '') and 'PM2.5' in col), None)
    
    correlation, mae = np.nan, np.nan
    if s1_col and s2_col:
        # Coerce to numeric
        df[s1_col] = pd.to_numeric(df[s1_col], errors='coerce')
        df[s2_col] = pd.to_numeric(df[s2_col], errors='coerce')
        valid_pm = df[[s1_col, s2_col]].dropna()
        if len(valid_pm) > 10:
            correlation = valid_pm.iloc[:, 0].corr(valid_pm.iloc[:, 1])
            mae = np.mean(np.abs(valid_pm.iloc[:, 0] - valid_pm.iloc[:, 1]))

    # 3. Battery Performance
    # Looking for severe depletion < 3.3V
    battery_col = next((col for col in df.columns if 'Battery' in col), None)
    
    if battery_col:
        df[battery_col] = pd.to_numeric(df[battery_col], errors='coerce')
        battery = df[battery_col].dropna()
    if battery_col and not battery.empty:
        avg_battery = battery.mean()
        min_battery = battery.min()
        pct_below_3_3 = (battery < 3.3).sum() / len(battery) * 100
        pct_below_3_5 = (battery < 3.5).sum() / len(battery) * 100
    else:
        avg_battery = np.nan
        min_battery = np.nan
        pct_below_3_3 = np.nan
        pct_below_3_5 = np.nan

    return {
        'device_name': device_name,
        'uptime_pct': uptime_percentage,
        'correlation_pm25': correlation,
        'mae_pm25': mae,
        'avg_battery_v': avg_battery,
        'min_battery_v': min_battery,
        'pct_time_below_3.3V': pct_below_3_3,
        'pct_time_below_3.5V': pct_below_3_5,
        'total_records': len(df)
    }

def main():
    print("Starting analysis...")
    csv_files = glob.glob(os.path.join(DATA_DIR, "*.csv"))
    print(f"Found {len(csv_files)} files.")
    
    results = []
    for file in csv_files:
        res = analyze_device(file)
        if res:
            results.append(res)
            
    df_results = pd.DataFrame(results)
    
    # Save raw results
    results_csv_path = os.path.join(ARTIFACTS_DIR, "scratch", "network_metrics.csv")
    os.makedirs(os.path.dirname(results_csv_path), exist_ok=True)
    df_results.to_csv(results_csv_path, index=False)
    print(f"Saved metrics to {results_csv_path}")

    # Visualizations
    sns.set_theme(style="whitegrid")

    # 1. Uptime Distribution
    plt.figure(figsize=(10, 6))
    sns.histplot(df_results['uptime_pct'], bins=20, kde=True, color='skyblue')
    plt.title('Distribution of Device Uptimes (Target: >= 6 readings/hr)')
    plt.xlabel('Uptime (%)')
    plt.ylabel('Number of Devices')
    plt.axvline(df_results['uptime_pct'].mean(), color='red', linestyle='dashed', linewidth=1, label=f"Mean: {df_results['uptime_pct'].mean():.1f}%")
    plt.legend()
    plt.savefig(os.path.join(ARTIFACTS_DIR, 'uptime_distribution.png'))
    plt.close()

    # 2. Sensor Correlation
    plt.figure(figsize=(10, 6))
    sns.histplot(df_results['correlation_pm25'], bins=20, kde=True, color='lightgreen')
    plt.title('Distribution of Sensor Correlation (PM2.5)')
    plt.xlabel('Pearson Correlation Coefficient')
    plt.ylabel('Number of Devices')
    plt.savefig(os.path.join(ARTIFACTS_DIR, 'sensor_correlation.png'))
    plt.close()

    # 3. Sensor Error Margin (MAE)
    plt.figure(figsize=(10, 6))
    sns.histplot(df_results['mae_pm25'], bins=20, kde=True, color='salmon')
    plt.title('Distribution of Mean Absolute Error between Sensors (PM2.5)')
    plt.xlabel('MAE (ug/m3)')
    plt.ylabel('Number of Devices')
    plt.savefig(os.path.join(ARTIFACTS_DIR, 'error_margins.png'))
    plt.close()

    # 4. Battery Performance vs Uptime
    plt.figure(figsize=(10, 6))
    sns.scatterplot(data=df_results, x='pct_time_below_3.3V', y='uptime_pct', size='total_records', sizes=(20, 200), alpha=0.7)
    plt.title('Device Uptime vs. Time with Severely Depleted Battery (< 3.3V)')
    plt.xlabel('% of Time Battery < 3.3V')
    plt.ylabel('Uptime (%)')
    plt.savefig(os.path.join(ARTIFACTS_DIR, 'battery_vs_uptime.png'))
    plt.close()

    print("Analysis complete. Visualizations saved.")

if __name__ == "__main__":
    main()
