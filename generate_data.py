import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta

# Constants
NUM_ROWS = 300
HOUSES = [f'H{i:03d}' for i in range(1, 21)] # 20 Houses
SENSORS = ['Water', 'Electric', 'Gas', 'Temp']
ALERT_TYPES = ['Leak', 'Overload', 'Pressure Drop', 'Overheat', 'Disconnect']
SEVERITY = ['Low', 'Medium', 'High', 'Critical']
STATUS = ['Open', 'Investigating', 'Resolved', 'False Positive']

def generate_sensor_data():
    data = []
    start_time = datetime.now() - timedelta(days=1)
    
    for i in range(NUM_ROWS):
        timestamp = start_time + timedelta(minutes=i*5)
        house_id = random.choice(HOUSES)
        
        # Simulate realistic data
        water_flow = max(0, np.random.normal(10, 2))  # Liters/min
        electric_load = max(0, np.random.normal(500, 50)) # Watts
        gas_pressure = max(0, np.random.normal(30, 1)) # PSI
        temperature = np.random.normal(22, 3) # Celsius
        
        data.append([timestamp, house_id, water_flow, electric_load, gas_pressure, temperature])
        
    df = pd.DataFrame(data, columns=['timestamp', 'house_id', 'water_flow', 'electric_load', 'gas_pressure', 'temperature'])
    return df

def generate_incident_logs():
    data = []
    for _ in range(NUM_ROWS):
        alert_type = random.choice(ALERT_TYPES)
        severity = random.choice(SEVERITY)
        sensor = random.choice(SENSORS)
        status = random.choice(STATUS)
        
        recommended_action = "Check system manual"
        if severity == 'Critical':
            recommended_action = "Immediate dispatch required"
        elif severity == 'High':
            recommended_action = "Schedule maintenance"
        elif severity == 'Medium':
            recommended_action = "Monitor closely"
            
        data.append([alert_type, severity, sensor, status, recommended_action])
        
    df = pd.DataFrame(data, columns=['alert_type', 'severity', 'sensor', 'status', 'recommended_action'])
    # Add an ID column for joining later if needed, though not strictly requested
    df['log_id'] = range(1, NUM_ROWS + 1)
    return df

def generate_config():
    data = []
    # One config per sensor type
    configs = [
        ('Water', 0, 20, 18, 'Shut off valve'),
        ('Electric', 0, 1000, 900, 'Trip breaker'),
        ('Gas', 25, 35, 33, 'Ventilate'),
        ('Temp', 15, 30, 28, 'Activate Cooling')
    ]
    
    # Repeat to fill 300 rows if strictly required, or just replicate for houses
    # The prompt asks for 3 datasets of 300 rows. A config table usually isn't 300 rows long unless it's per device/sensor instance.
    # Let's assume it's per house per sensor or just repeated to meet the constraint.
    # We will generate enough to cover the constraint.
    
    for i in range(NUM_ROWS):
        sensor_type, safe_min, safe_max, crit, action = configs[i % len(configs)]
        data.append([sensor_type, safe_min, safe_max, crit, action])
        
    df = pd.DataFrame(data, columns=['sensor_type', 'safe_min', 'safe_max', 'critical_threshold', 'auto_action'])
    return df

if __name__ == "__main__":
    print("Generating datasets...")
    
    df_sensor = generate_sensor_data()
    df_sensor.to_csv("sensor_metrics.csv", index=False)
    print(f"Generated sensor_metrics.csv ({len(df_sensor)} rows)")
    
    df_logs = generate_incident_logs()
    df_logs.to_csv("incident_logs.csv", index=False)
    print(f"Generated incident_logs.csv ({len(df_logs)} rows)")
    
    df_config = generate_config()
    df_config.to_csv("sensor_config.csv", index=False)
    print(f"Generated sensor_config.csv ({len(df_config)} rows)")
    
    print("Done!")
