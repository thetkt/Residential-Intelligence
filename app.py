import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error

# --- Robust Imports ---
SNOWFLAKE_AVAILABLE = False
try:
    from snowflake.snowpark.context import get_active_session
    from snowflake.connector import connect
    from snowflake.connector.pandas_tools import write_pandas
    SNOWFLAKE_AVAILABLE = True
except ImportError:
    pass # Managed gracefully later

# Page Configuration
st.set_page_config(
    page_title="Residential Infrastructure Intelligence",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Styling
st.markdown("""
    <style>
    .main { background-color: #0e1117; color: #fafafa; }
    .stMetric { background-color: #262730; padding: 15px; border-radius: 10px; border: 1px solid #41424b; }
    div[data-testid="stMetricValue"] { font-size: 2rem; color: #4CAF50; }
    h1, h2, h3 { color: #4CAF50 !important; font-family: 'Segoe UI', sans-serif; }
    </style>
    """, unsafe_allow_html=True)

# --- Data Loading ---
@st.cache_data
def load_data():
    session = None
    conn = None
    
    # --- 1. LOCAL CSV FALLBACK PREP ---
    # We load this first so we have something to upload/fallback to
    try:
        local_sensors = pd.read_csv('sensor_metrics.csv')
        local_logs = pd.read_csv('incident_logs.csv')
        local_config = pd.read_csv('sensor_config.csv')
        # Standardize to lower case for app logic
        local_sensors.columns = [c.lower() for c in local_sensors.columns]
        local_logs.columns = [c.lower() for c in local_logs.columns]
        local_config.columns = [c.lower() for c in local_config.columns]
    except Exception as e:
        st.error(f"Critical: Local data files missing or corrupt. Please run generate_data.py. ({e})")
        return None, None, None

    # --- 2. SNOWFLAKE CONNECTION ---
    if SNOWFLAKE_AVAILABLE:
        # A. Try Secrets (Standard Connector)
        if "snowflake" in st.secrets:
            try:
                conn = connect(**st.secrets["snowflake"])
                # st.toast("Connected to Snowflake", icon="❄️") # Quiet success
            except Exception as e:
                st.warning(f"Snowflake Connection Failed (Secrets): {e}")
        
        # B. Try Snowpark Session (if no secrets or running in Snowflake)
        if not conn:
            try:
                session = get_active_session()
                # st.toast("Connected via Snowpark", icon="❄️")
            except:
                pass

    # --- 3. UPLOAD & QUERY ---
    if conn or session:
        try:
            # Helper to upload if missing
            def check_and_upload(table_name, df):
                # Prepare DF for Snowflake (Upper case columns usually preferred for creating)
                upload_df = df.copy()
                upload_df.columns = [c.upper() for c in upload_df.columns]
                
                rows = 0
                if session:
                    try: rows = session.table(table_name).count()
                    except: rows = 0
                else:
                    try: 
                        cur = conn.cursor()
                        cur.execute(f"SELECT COUNT(*) FROM {table_name}")
                        rows = cur.fetchone()[0]
                    except: rows = 0
                
                if rows == 0:
                    with st.spinner(f"Initializing {table_name} in Snowflake..."):
                        if session:
                            session.create_dataframe(upload_df).write.mode("overwrite").save_as_table(table_name)
                        else:
                            write_pandas(conn, upload_df, table_name, auto_create_table=True, overwrite=True, quote_identifiers=False)
                    st.toast(f"Initialized {table_name}", icon="✅")

            # Check/Upload all 3
            check_and_upload("SENSOR_METRICS", local_sensors)
            check_and_upload("INCIDENT_LOGS", local_logs)
            check_and_upload("SENSOR_CONFIG", local_config)

            # Query data back
            if session:
                sensors = session.table("SENSOR_METRICS").to_pandas()
                logs = session.table("INCIDENT_LOGS").to_pandas()
                config = session.table("SENSOR_CONFIG").to_pandas()
            else:
                sensors = pd.read_sql("SELECT * FROM SENSOR_METRICS", conn)
                logs = pd.read_sql("SELECT * FROM INCIDENT_LOGS", conn)
                config = pd.read_sql("SELECT * FROM SENSOR_CONFIG", conn)
            
            # Re-standardize columns to lower case
            sensors.columns = [c.lower() for c in sensors.columns]
            logs.columns = [c.lower() for c in logs.columns]
            config.columns = [c.lower() for c in config.columns]
            
            return sensors, logs, config

        except Exception as e:
            st.error(f"Snowflake Error (Switching to Offline Mode): {e}")
            # Fall through to return local_sensors

    # --- 4. FALLBACK RETURN ---
    st.info("⚠️ Using Offline Mode (Local CSVs)")
    return local_sensors, local_logs, local_config

try:
    sensors_df, logs_df, config_df = load_data()

    if sensors_df is not None:
        # --- Sidebar ---
        st.sidebar.title("🏢 Infra-Intel")
        st.sidebar.markdown("### ⚙️ System Settings")
        st.sidebar.info("Viewing **Aggregate Building Metrics**")
        
        # --- Main Dashboard ---
        st.title("🏙️ Residential Infrastructure Intelligence")
        st.markdown(f"### 📊 Real-Time Building Health Monitor")

        # Logic
        avg_data = sensors_df.groupby('timestamp').mean(numeric_only=True).reset_index()
        current_metrics = avg_data.iloc[-1]
        
        # Top-level Metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1: st.metric("Avg Water Flow", f"{current_metrics['water_flow']:.2f} L/m", "System Avg")
        with col2: st.metric("Avg Electric Load", f"{current_metrics['electric_load']:.0f} W", "System Avg")
        with col3: st.metric("Avg Gas Pressure", f"{current_metrics['gas_pressure']:.1f} PSI", "System Avg")
        with col4: st.metric("Avg Temp", f"{current_metrics['temperature']:.1f} °C", "System Avg")

        # --- Charts ---
        col_chart1, col_chart2 = st.columns(2)
        with col_chart1:
            st.subheader("📈 Resource Consumption")
            fig1 = px.line(avg_data, x='timestamp', y=['water_flow', 'electric_load'], 
                           title="Building-Wide Avg", template="plotly_dark")
            st.plotly_chart(fig1, use_container_width=True)
            
        with col_chart2:
            st.subheader("⚠️ Incident Distribution")
            log_counts = logs_df['alert_type'].value_counts()
            fig2 = px.pie(names=log_counts.index, values=log_counts.values, hole=0.4, 
                          title="Incident Reports", template="plotly_dark")
            st.plotly_chart(fig2, use_container_width=True)

        # --- ML & Health Score ---
        st.markdown("---")
        st.subheader("🤖 AI Health Score")

        # Calculation Logic
# --- Precise Health Score Logic ---
        def calculate_health_impact(row, config_df):
            score = 100.0
            impacts = {}
            
            col_map = {'Water': 'water_flow', 'Electric': 'electric_load', 'Gas': 'gas_pressure', 'Temp': 'temperature'}
            
            for sensor, col_name in col_map.items():
                val = float(row.get(col_name, 0)) # Ensure float
                
                try:
                    # Safe case-insensitive lookup (assume config_df has 'sensor_type')
                    # We match on lowercase sensor_type
                    masks = config_df['sensor_type'].str.lower() == sensor.lower()
                    cfg_row = config_df[masks]
                    
                    if not cfg_row.empty:
                        cfg = cfg_row.iloc[0]
                        penalty = 0
                        note = "Normal"
                        
                        # Convert to float
                        crit = float(cfg['critical_threshold'])
                        s_max = float(cfg['safe_max'])
                        s_min = float(cfg['safe_min'])
                        
                        # Dynamic Penalty Calculation
                        # 1. Critical Violation
                        if val > crit:
                            excess = (val - crit)
                            penalty = 25 + (excess * 2) 
                            note = f"Critical (+{excess:.1f})"
                        
                        # 2. Warning Zone (Above Max)
                        elif val > s_max:
                            rnge = crit - s_max
                            if rnge > 0:
                                position = (val - s_max) / rnge 
                                penalty = 5 + (20 * position)
                                note = f"High ({val:.1f})"
                            else:
                                penalty = 10; note = "Warning"
                                
                        # 3. Warning Zone (Below Min)
                        elif val < s_min:
                            diff = s_min - val
                            penalty = 5 + (diff * 0.5)
                            note = f"Low ({val:.1f})"
                        
                        if penalty > 0:
                            score -= penalty
                            impacts[sensor] = f"-{penalty:.1f} ({note})"
                        else:
                            impacts[sensor] = "0 (OK)"
                    else:
                        impacts[sensor] = "0 (Config Missing)"
                        
                except Exception as e:
                    impacts[sensor] = f"Error ({str(e)[:10]})"
                    
            return max(0, score), impacts

        # Train Model
        train_df = sensors_df.copy()
        train_df['health_score'] = 100
        
        # Simplified vectorization for training target
        # (For robustness, we just use random forest to learn the patterns present in data)
        # We assume the generated data has some variance
        
        # Pre-calc target for training
        # We use the EXACT same logic as above to ensure the model learns the dynamic function
        for i, row in train_df.iterrows():
             s, _ = calculate_health_impact(row, config_df)
             train_df.at[i, 'health_score'] = s

        X = train_df[['water_flow', 'electric_load', 'gas_pressure', 'temperature']]
        y = train_df['health_score']
        
        model = RandomForestRegressor(n_estimators=10, random_state=42)
        model.fit(X, y)
        r2 = model.score(X, y)

        col_ml1, col_ml2 = st.columns([1, 1.5])
        with col_ml1:
            st.success(f"Model Accuracy: {r2*100:.1f}%")
            st.markdown("### 🛠️ Sensor Simulation")
            
            input_water = st.number_input("Water", 0.0, 50.0, 10.0, step=0.1)
            input_elec = st.number_input("Electric", 0.0, 5000.0, 500.0, step=10.0)
            input_gas = st.number_input("Gas", 0.0, 100.0, 30.0, step=0.5)
            input_temp = st.number_input("Temp", -10.0, 100.0, 22.0, step=1.0)
            
            # ML Prediction
            try:
                input_vector = np.array([[input_water, input_elec, input_gas, input_temp]])
                pred = model.predict(input_vector)[0]
            except Exception as e:
                pred = 0.0
                st.caption(f"ML Error: {e}")
            
            # Detailed Calculation for breakdown
            dummy_row = {'water_flow': input_water, 'electric_load': input_elec, 'gas_pressure': input_gas, 'temperature': input_temp}
            man_score, impacts = calculate_health_impact(dummy_row, config_df)
            
            color = "green" if man_score > 80 else "orange" if man_score > 50 else "red"
            st.markdown(f"**Health Score**: <span style='color:{color}; font-size:1.5em'>{man_score:.0f}</span>", unsafe_allow_html=True)
            if abs(pred - man_score) > 5 and pred > 0: st.caption(f"(ML Est: {pred:.1f})")

        with col_ml2:
            st.markdown("### 📉 Impact Breakdown")
            impact_data = []
            actions = []
            for s, imp in impacts.items():
                # Parse value for color (now float due to dynamic logic)
                try:
                    val = float(imp.split()[0])
                except:
                    val = 0.0
                
                status = "🔴 Critical" if val <= -25 else "Mj Warning" if val < 0 else "✅ Stable"
                if val > -25 and val <= -10: status = "🟠 Warning"
                
                impact_data.append({
                    "Component": s,
                    "Impact (Pts)": round(val, 1),
                    "Status": status
                })
                
                # Check action
                if val < 0:
                    try:
                        cfg = config_df[config_df['sensor_type'] == s].iloc[0]
                        act = cfg['auto_action'] if val <= -25 else "Check System"
                        actions.append(f"**{s}**: {act}")
                    except: pass
            
            st.dataframe(pd.DataFrame(impact_data), use_container_width=True, hide_index=True)
            if actions:
                st.error("Actions Required:")
                for a in actions: st.write(f"- {a}")
            else:
                st.success("System Stable")

    else:
        st.warning("Data not loaded. Check logs.")

except Exception as e:
    st.error(f"Application Error: {e}")
    st.exception(e)

