# Nairobi Air Quality Network Performance Report

## Overview
This report summarizes the performance of 73 air quality monitoring devices in Nairobi over a 1-year period (August 2025 - August 2026). The analysis evaluates device uptime, sensor correlation, error margins, and battery performance based on hourly transmission expectations and voltage thresholds.

---

## Key Findings

### 1. Network Uptime
*Target: ≥ 6 valid readings per hour*

- **Average Network Uptime**: 54.6%
- **Best Performing Device**: 90.4% uptime
- **Worst Performing Devices**:
  - G569 (6.7% uptime)
  - G5372 (10.1% uptime)
  - G555 (13.0% uptime)
  *(Note: A device tagged "2025-08-19" recorded only 0.85% uptime, likely indicating immediate failure or misconfiguration)*

Overall, network uptime is moderately low. Only 25% of the network achieves above 72% uptime, suggesting widespread connectivity or power-related dropouts.

![Uptime Distribution](uptime_distribution.png)

### 2. Sensor Correlation (PM2.5)
The devices feature dual sensors to validate readings. A high correlation coefficient (closer to 1.0) indicates that both sensors are reading the environment consistently.

- **Average Pearson Correlation**: 0.72
- **Median Correlation**: 0.92
- **Variance**: While the median is strong (0.92), the lower average (0.72) indicates a subset of devices with severe sensor drift or failure, dragging down the mean. 25% of devices have a correlation below 0.49.

![Sensor Correlation](sensor_correlation.png)

### 3. Error Margins (MAE)
The Mean Absolute Error (MAE) measures the raw difference in ug/m3 between Sensor 1 and Sensor 2.

![Error Margins](error_margins.png)

### 4. Battery Performance
The devices are solar-powered, floating at ~4.2V and considered severely depleted below 3.2V. We analyzed the percentage of time devices spent in critically low battery states.

- **Time spent < 3.5V**: Network average is 5.1%.
- **Time spent < 3.3V (Severe Depletion)**: Generally low, but specific devices struggle significantly:
  - G558: 8.5% of the year spent < 3.3V
  - G5408: 4.7% of the year spent < 3.3V
  - G5372: 4.6% of the year spent < 3.3V (correlates with its extremely low 10.1% uptime)

![Battery vs Uptime](battery_vs_uptime.png)

---

## Recommendations
1. **Targeted Maintenance**: Prioritize field visits for devices G569, G5372, and G555 due to critical uptime failures. G5372, in particular, shows symptoms of severe battery degradation.
2. **Sensor Calibration**: Investigate the bottom 25% of devices showing a correlation of < 0.49. One of the two sensors in these devices has likely failed or become blocked by debris, leading to unaligned readings.
3. **Solar Panel/Battery Audit**: Devices spending more than 4% of their time below 3.3V (like G558 and G5408) may have degraded batteries or obstructed solar panels, severely impacting their nighttime data transmission.
