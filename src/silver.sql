CREATE TEMP VIEW silver AS
SELECT
    dteday AS service_date,
    date_part('year', dteday)::SMALLINT AS service_year,
    date_part('month', dteday)::TINYINT AS service_month,
    hr AS hour_of_day,
    workingday = 1 AS is_workday,
    weathersit AS weather_code,
    CASE
        WHEN hr BETWEEN 7 AND 9 OR hr BETWEEN 16 AND 18 THEN 'commute'
        WHEN hr BETWEEN 10 AND 15 THEN 'midday'
    END AS period,
    casual AS casual_rides,
    registered AS registered_rides,
    cnt AS total_rides
FROM bronze;
