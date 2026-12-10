# Capital Bikeshare demand under light precipitation

**Authors** · WANG, Jerry and DEDUIT, Luana (Gr11)

**Prerequisites** · Onyxia `vscode-pyspark`, Python 3.11+, Git, internet access and an active Onyxia S3 profile. If needed, open Data Storage in the Onyxia portal and run the setup script from S3 Profile Details in the VS Code terminal.

**Dataset** · Hadi Fanaee-T, [UCI Bike Sharing](https://doi.org/10.24432/C5W894), original [hour.csv archive](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Downloaded 9 December 2026. Raw CSV size 1,156,736 bytes (1.157 MB), 17,379 observations. The script downloads the source and checks its SHA-256.

**Problem** · How does hourly Capital Bikeshare demand differ between clear weather and light precipitation on working days in 2011–2012? We compare commute hours (07–09 and 16–18) with midday (10–15), for casual, registered and total rentals, balancing weather groups by year, month and clock hour.

**S3** · Bronze at `s3://user-j-wang-ece/bigdata-project/raw/hour.csv`. Silver, Gold and validation outputs at `s3://user-j-wang-ece/bigdata-project/processed/<run-id>/`. The latter contains `silver.parquet`, `weather_impact.csv`, checks and `_SUCCESS.json`. The commands use the current namespace for other users.

**Reproduction** · Run in the Onyxia terminal.

```bash
cd /home/onyxia/work
git clone https://github.com/jerrywng/bigdata_project.git
cd bigdata_project
python3 -m venv .venv
.venv/bin/python -m pip install -r src/requirements.txt
.venv/bin/python src/pipeline.py run
for view in 01 02 03; do .venv/bin/python src/pipeline.py evidence "$view"; done
```

The script uses `KUBERNETES_NAMESPACE` by default. Pass `--bucket <bucket>` to override it, or set `S3_ENDPOINT_URL` if the profile lacks an endpoint. If S3 returns InvalidAccessKeyId or ExpiredToken, refresh the Onyxia S3 profile and rerun `src/pipeline.py run` with the same Python executable. Each attempt writes a fresh processed prefix. Use only runs with `_SUCCESS.json`. Add `--local` for a run without S3. Screenshot instructions are in [evidence/](evidence/). An independent standard-library check of the −42.67 % commute result is in [evidence/04_luana_independent_check.md](evidence/04_luana_independent_check.md).
