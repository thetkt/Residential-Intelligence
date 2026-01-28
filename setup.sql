-- 1. Setup Database and Schema
CREATE DATABASE IF NOT EXISTS RESIDENTIAL_INFRA_DB;
USE DATABASE RESIDENTIAL_INFRA_DB;
CREATE SCHEMA IF NOT EXISTS RAW_DATA;
USE SCHEMA RAW_DATA;

-- 2. Create Tables for Structured and Unstructured Data

-- Table 1: Sensor Metrics (Structured Time-Series)
CREATE OR REPLACE TABLE SENSOR_METRICS (
    TIMESTAMP TIMESTAMP_NTZ,
    HOUSE_ID VARCHAR(10),
    WATER_FLOW FLOAT,
    ELECTRIC_LOAD FLOAT,
    GAS_PRESSURE FLOAT,
    TEMPERATURE FLOAT
);

-- Table 2: Incident Logs (Semi-structured/Logs)
CREATE OR REPLACE TABLE INCIDENT_LOGS (
    ALERT_TYPE VARCHAR(50),
    SEVERITY VARCHAR(20),
    SENSOR VARCHAR(20),
    STATUS VARCHAR(20),
    RECOMMENDED_ACTION VARCHAR(255),
    RAW_LOG VARIANT -- Optional unstructured data support
);

-- Table 3: Configuration (Reference)
CREATE OR REPLACE TABLE SENSOR_CONFIG (
    SENSOR_TYPE VARCHAR(20),
    SAFE_MIN FLOAT,
    SAFE_MAX FLOAT,
    CRITICAL_THRESHOLD FLOAT,
    AUTO_ACTION VARCHAR(100)
);

-- 3. Dynamic Tables (for regular re-evaluation)
-- Example: Calculate average sensor readings per house per hour
CREATE OR REPLACE DYNAMIC TABLE SENSOR_HOURLY_AGG
    TARGET_LAG = '1 minute'
    WAREHOUSE = COMPUTE_WH
AS
SELECT 
    DATE_TRUNC('hour', TIMESTAMP) as HOUR_BUCKET,
    HOUSE_ID,
    AVG(WATER_FLOW) as AVG_WATER,
    AVG(ELECTRIC_LOAD) as AVG_ELECTRIC,
    AVG(GAS_PRESSURE) as AVG_GAS,
    AVG(TEMPERATURE) as AVG_TEMP
FROM SENSOR_METRICS
GROUP BY 1, 2;

-- 4. Streams & Tasks (Self-Healing Triggers)
-- Stream to track new incidents
CREATE OR REPLACE STREAM INCIDENT_STREAM ON TABLE INCIDENT_LOGS;

-- Task to process critical alerts automatically
CREATE OR REPLACE TASK PROCESS_CRITICAL_ALERTS
    WAREHOUSE = COMPUTE_WH
    SCHEDULE = '1 minute'
WHEN
    SYSTEM$STREAM_HAS_DATA('INCIDENT_STREAM')
AS
    -- In a real scenario, this might call a stored procedure or external function
    -- Here we just log it to a 'HISTORY' table (mocking self-healing action)
    INSERT INTO ALERT_HISTORY (ALERT_TYPE, ACTION_TAKEN, TIMESTAMP)
    SELECT 
        ALERT_TYPE,
        'Auto-Healing Triggered: ' || RECOMMENDED_ACTION,
        CURRENT_TIMESTAMP()
    FROM INCIDENT_STREAM
    WHERE SEVERITY = 'Critical';

-- 5. Cortex / AI SQL (Example usage for "Intelligence")
-- Assuming availability of Cortex functions
-- SELECT snowflake.cortex.complete('llama2-70b-chat', 'Analyze this incident log: ' || RECOMMENDED_ACTION) from INCIDENT_LOGS limit 5;
