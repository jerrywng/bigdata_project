# Onyxia execution evidence

The numbered screenshots must come from the actual Onyxia service. Display the output of the following commands after a successful run. Each view repeats the namespace, live UTC time, run identifier and project commit.

```bash
.venv/bin/python src/pipeline.py evidence 01
.venv/bin/python src/pipeline.py evidence 02
.venv/bin/python src/pipeline.py evidence 03
```

Save terminal screenshots as `01_s3_raw_and_processed.png`, `02_duckdb_pipeline.png` and `03_python_verification_and_benchmark.png`. View 01 lists the project objects returned by S3. View 02 shows the UCI download, S3 round trip and DuckDB stages. View 03 shows the independent Python verification and benchmark timings. Keep access keys and tokens outside each capture. Open the `runs/<run-id>/` directory in VS Code to download the matching execution and result files if needed.
