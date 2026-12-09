CREATE TEMP TABLE bronze AS
SELECT *
FROM read_csv(
    ?, header = true, auto_detect = false, delim = ',',
    columns = {
        'instant': 'INTEGER', 'dteday': 'DATE', 'season': 'TINYINT',
        'yr': 'TINYINT', 'mnth': 'TINYINT', 'hr': 'TINYINT',
        'holiday': 'TINYINT', 'weekday': 'TINYINT', 'workingday': 'TINYINT',
        'weathersit': 'TINYINT', 'temp': 'DECIMAL(8,6)', 'atemp': 'DECIMAL(8,6)',
        'hum': 'DECIMAL(8,6)', 'windspeed': 'DECIMAL(8,6)', 'casual': 'INTEGER',
        'registered': 'INTEGER', 'cnt': 'INTEGER'
    }
);
