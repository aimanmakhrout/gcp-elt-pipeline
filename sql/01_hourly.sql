CREATE OR REPLACE TABLE `{project}.{clean_dataset}.weather_hourly`
PARTITION BY obs_date
CLUSTER BY city
AS
SELECT
  city,
  PARSE_DATETIME('%Y-%m-%dT%H:%M', time)       AS observed_at,
  DATE(PARSE_DATETIME('%Y-%m-%dT%H:%M', time)) AS obs_date,
  temperature_2m,
  relative_humidity_2m,
  precipitation,
  wind_speed_10m,
  ingested_at
FROM (
  SELECT
    *,
    ROW_NUMBER() OVER (PARTITION BY city, time ORDER BY ingested_at DESC) AS rn
  FROM `{project}.{raw_dataset}.{raw_table}`
)
WHERE rn = 1;