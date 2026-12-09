-- Silver is a view over the materialized Parquet (or benchmark CSV).
-- Standardize both weather groups to the light-precipitation hours in shared strata.
WITH stratum AS (
    SELECT
        period, service_year, service_month, hour_of_day, rider_type,
        count(*) FILTER (WHERE weather_code = 1) AS clear_hours,
        count(*) FILTER (WHERE weather_code = 3) AS precip_hours,
        sum(rides) FILTER (WHERE weather_code = 1) AS clear_rides,
        sum(rides) FILTER (WHERE weather_code = 3) AS precip_rides
    FROM silver
    CROSS JOIN LATERAL (
        VALUES ('casual', casual_rides), ('registered', registered_rides), ('total', total_rides)
    ) AS riders(rider_type, rides)
    WHERE is_workday AND period IS NOT NULL AND weather_code IN (1, 3)
    GROUP BY period, service_year, service_month, hour_of_day, rider_type
),
estimates AS (
    SELECT
        period, rider_type,
        sum(clear_hours)::BIGINT AS eligible_clear_hours,
        sum(precip_hours)::BIGINT AS eligible_precip_hours,
        count(*) FILTER (WHERE clear_hours > 0 AND precip_hours > 0) AS shared_strata,
        sum(clear_hours) FILTER (WHERE clear_hours > 0 AND precip_hours > 0)::BIGINT AS matched_clear_hours,
        sum(precip_hours) FILTER (WHERE clear_hours > 0 AND precip_hours > 0)::BIGINT AS matched_precip_hours,
        sum(clear_rides) / nullif(sum(clear_hours), 0) AS crude_clear_mean,
        sum(precip_rides) / nullif(sum(precip_hours), 0) AS crude_precip_mean,
        sum(precip_hours * clear_rides / nullif(clear_hours, 0))
            FILTER (WHERE clear_hours > 0 AND precip_hours > 0)
            / nullif(sum(precip_hours) FILTER (WHERE clear_hours > 0 AND precip_hours > 0), 0) AS adjusted_clear_mean,
        sum(precip_rides) FILTER (WHERE clear_hours > 0 AND precip_hours > 0)
            / nullif(sum(precip_hours) FILTER (WHERE clear_hours > 0 AND precip_hours > 0), 0) AS adjusted_precip_mean
    FROM stratum
    GROUP BY period, rider_type
)
SELECT
    period, rider_type,
    eligible_clear_hours, eligible_precip_hours,
    shared_strata, matched_clear_hours, matched_precip_hours,
    round(100.0 * matched_precip_hours / nullif(eligible_precip_hours, 0), 6) AS precip_support_pct,
    round(crude_clear_mean, 6) AS crude_clear_mean,
    round(crude_precip_mean, 6) AS crude_precip_mean,
    round(adjusted_clear_mean, 6) AS adjusted_clear_mean,
    round(adjusted_precip_mean, 6) AS adjusted_precip_mean,
    round(adjusted_precip_mean - adjusted_clear_mean, 6) AS adjusted_delta,
    round(100.0 * (adjusted_precip_mean / nullif(adjusted_clear_mean, 0) - 1), 6) AS adjusted_delta_pct
FROM estimates
ORDER BY period, rider_type;
