WITH coverage AS (
    SELECT slot
    FROM generate_series(
        TIMESTAMP '2011-01-01 00:00:00',
        TIMESTAMP '2012-12-31 23:00:00',
        INTERVAL '1 hour'
    ) AS expected(slot)
    ANTI JOIN bronze b ON expected.slot = b.dteday + b.hr * INTERVAL '1 hour'
),
schedule AS (
    SELECT dteday, bool_or(workingday = 1) AS is_workday FROM bronze GROUP BY dteday
)
SELECT
    count(*) AS raw_rows,
    count(*) - count(DISTINCT instant) AS duplicate_or_null_ids,
    count(*) - count(DISTINCT (dteday, hr)) AS duplicate_hour_slots,
    count(*) FILTER (WHERE
        dteday IS NULL OR hr IS NULL OR workingday IS NULL OR weathersit IS NULL
        OR holiday IS NULL OR weekday IS NULL OR yr IS NULL OR mnth IS NULL
        OR casual IS NULL OR registered IS NULL OR cnt IS NULL
        OR dteday NOT BETWEEN DATE '2011-01-01' AND DATE '2012-12-31'
        OR hr NOT BETWEEN 0 AND 23 OR weathersit NOT BETWEEN 1 AND 4
        OR holiday NOT IN (0, 1) OR weekday != dayofweek(dteday)
        OR yr != year(dteday) - 2011 OR mnth != month(dteday)
        OR workingday != CASE WHEN weekday BETWEEN 1 AND 5 AND holiday = 0 THEN 1 ELSE 0 END
        OR casual < 0 OR registered < 0 OR cnt != casual + registered
    ) AS invalid_analytical_rows,
    (SELECT count(*) FROM coverage) AS missing_calendar_slots,
    (SELECT min(slot)::VARCHAR FROM coverage) AS first_missing_calendar_slot,
    (SELECT count(*) FROM coverage JOIN schedule ON slot::DATE = dteday
        WHERE is_workday AND hour(slot) BETWEEN 7 AND 18) AS missing_workday_study_slots,
    (SELECT min(slot)::VARCHAR FROM coverage JOIN schedule ON slot::DATE = dteday
        WHERE is_workday AND hour(slot) BETWEEN 7 AND 18) AS first_missing_workday_study_slot,
    count(*) FILTER (WHERE hum = 0) AS zero_humidity_rows,
    min((dteday + hr * INTERVAL '1 hour')::VARCHAR) FILTER (WHERE hum = 0) AS first_zero_humidity,
    count(*) FILTER (WHERE weathersit = 1) AS clear_rows,
    count(*) FILTER (WHERE weathersit = 2) AS mist_cloud_rows,
    count(*) FILTER (WHERE weathersit = 3) AS light_precip_rows,
    count(*) FILTER (WHERE weathersit = 4) AS severe_weather_rows,
    min((dteday + hr * INTERVAL '1 hour')::VARCHAR) FILTER (WHERE weathersit = 4) AS first_severe_weather,
    sum(cnt) AS source_rental_total
FROM bronze;
