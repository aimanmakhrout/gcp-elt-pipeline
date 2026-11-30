CREATE OR REPLACE TABLE `{project}.{clean_dataset}.weather_daily`
PARTITION BY obs_date
CLUSTER BY city
AS
SELECT
  city,
  obs_date,
  ROUND(AVG(temperature_2m), 1)       AS temp_avg,
  MIN(temperature_2m)                 AS temp_min,
  MAX(temperature_2m)                 AS temp_max,
  ROUND(AVG(relative_humidity_2m), 1) AS humidity_avg,
  ROUND(SUM(precipitation), 1)        AS precipitation_total,
  MAX(wind_speed_10m)                 AS wind_max,
  COUNT(*)                            AS hours_count
FROM `{project}.{clean_dataset}.weather_hourly`
GROUP BY city, obs_date;