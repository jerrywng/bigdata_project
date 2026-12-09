"""Build the four-page report from a completed local or Onyxia run."""
import argparse
import csv
import json
from pathlib import Path
from statistics import median
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

from source import sha256

REPOSITORY = "https://github.com/jerrywng/bigdata_project"
UCI = "https://doi.org/10.24432/C5W894"
EVIDENCE_FILES = {
    "01": "01_s3_raw_and_processed.png",
    "02": "02_duckdb_pipeline.png",
    "03": "03_python_verification_and_benchmark.png",
}
INK = colors.HexColor("#15313D")
TEAL = colors.HexColor("#0D675F")
MUTED = colors.HexColor("#526872")
PALE = colors.HexColor("#EAF3F1")
RULE = colors.HexColor("#CBDDD9")
WHITE = colors.white
WIDTH = 497


def style(name, size, leading, color=INK, bold=False, before=0, after=0):
    return ParagraphStyle(
        name, fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
        leading=leading, textColor=color, spaceBefore=before, spaceAfter=after,
    )


STYLES = {
    "tag": style("tag", 9, 12, TEAL, True, 0, 10),
    "title": style("title", 30, 33, INK, True, 0, 12),
    "intro": style("intro", 12, 17, MUTED, False, 0, 12),
    "section": style("section", 15, 20, TEAL, True, 11, 5),
    "body": style("body", 10.1, 14.1, INK, False, 0, 7),
    "small": style("small", 8.6, 12, MUTED, False, 0, 5),
    "cell": style("cell", 9, 12),
    "header": style("header", 9, 12, WHITE, True),
}


def paragraph(text, role="body"):
    return Paragraph(text, STYLES[role])


def link(url, label):
    return f'<link href="{escape(url)}" color="#0D675F"><u>{escape(label)}</u></link>'


def table(rows, widths):
    cells = [
        [paragraph(str(cell), "header" if row_no == 0 else "cell") for cell in row]
        for row_no, row in enumerate(rows)
    ]
    result = Table(cells, colWidths=widths, hAlign="LEFT", repeatRows=1)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, WHITE]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, RULE),
    ]))
    return result


def page_header(label, heading, subtitle):
    return [paragraph(label, "tag"), paragraph(heading, "title"), paragraph(subtitle, "intro")]


def footer(page, doc):
    page.setStrokeColor(RULE)
    page.line(49, 45, 546, 45)
    page.setFont("Helvetica", 9)
    page.setFillColor(MUTED)
    page.drawString(49, 30, "ECE Big Data Framework / Gr11")
    page.drawRightString(546, 30, f"{doc.page} / 4")


def workflow():
    drawing = Drawing(WIDTH, 105)
    stages = [
        ("UCI source", "Original hour.csv", "Pinned SHA-256"),
        ("Bronze / Onyxia S3", "Upload and read back", "Verify source bytes"),
        ("Silver / DuckDB", "Type and audit rows", "Write ZSTD Parquet"),
        ("Gold / DuckDB + S3", "Estimate demand", "Verify with Python"),
    ]
    for index, (title, first, second) in enumerate(stages):
        x = index * 127
        drawing.add(Rect(x, 21, 116, 72, fillColor=PALE, strokeColor=RULE, rx=5, ry=5))
        drawing.add(String(x + 8, 72, title, fontName="Helvetica-Bold", fontSize=9, fillColor=TEAL))
        drawing.add(String(x + 8, 53, first, fontSize=8.7, fillColor=INK))
        drawing.add(String(x + 8, 39, second, fontSize=8.7, fillColor=MUTED))
        if index < len(stages) - 1:
            drawing.add(Line(x + 116, 57, x + 126, 57, strokeColor=TEAL))
            drawing.add(Polygon([x + 126, 57, x + 122, 60, x + 122, 54], fillColor=TEAL, strokeColor=None))
    drawing.add(String(0, 5, "The Python check reads Bronze and compares all metrics against the published Gold CSV.",
                       fontSize=9, fillColor=MUTED))
    return drawing


def demand_chart(rows):
    drawing = Drawing(WIDTH, 148)
    x0 = 112
    scale = 0.74
    soft_teal = colors.HexColor("#8ABAB2")
    for value in (0, 100, 200, 300, 400):
        x = x0 + value * scale
        drawing.add(Line(x, 20, x, 124, strokeColor=RULE, strokeWidth=0.5))
        drawing.add(String(x, 8, str(value), textAnchor="middle", fontSize=8, fillColor=MUTED))
    for period, y in (("commute", 97), ("midday", 48)):
        drawing.add(String(0, y, period.capitalize(), fontName="Helvetica-Bold", fontSize=10, fillColor=INK))
        row = rows[period, "total"]
        for offset, field, fill in ((4, "adjusted_clear_mean", TEAL), (-13, "adjusted_precip_mean", soft_teal)):
            value = float(row[field])
            drawing.add(Rect(x0, y + offset, value * scale, 12, fillColor=fill, strokeColor=None))
            drawing.add(String(x0 + value * scale + 7, y + offset + 2.5, f"{value:.1f}", fontSize=8.5, fillColor=INK))
    drawing.add(Rect(x0, 132, 9, 9, fillColor=TEAL, strokeColor=None))
    drawing.add(String(x0 + 14, 132, "Clear", fontSize=9, fillColor=INK))
    drawing.add(Rect(x0 + 65, 132, 9, 9, fillColor=soft_teal, strokeColor=None))
    drawing.add(String(x0 + 79, 132, "Light precipitation", fontSize=9, fillColor=INK))
    return drawing


def page_one():
    return page_header(
        "ECE BIG DATA FRAMEWORK / GROUP 11",
        "Capital Bikeshare demand<br/>under light precipitation",
        "WANG, Jerry and DEDUIT, Luana<br/>" + link(REPOSITORY, "Public project repository"),
    ) + [
        paragraph("Research question", "section"),
        paragraph("How does hourly rental demand differ between clear weather and light precipitation on working "
                  "days in 2011–2012? We compare commute hours (07–09 and 16–18) with midday (10–15), reporting "
                  "casual, registered and total rentals. The estimates describe ridership associations that can "
                  "inform hour-specific demand planning."),
        paragraph("Dataset", "section"),
        paragraph("The UCI Bike Sharing dataset, published by Hadi Fanaee-T, contains Washington, D.C. Capital Bikeshare "
                  "counts linked to hourly weather and calendar fields. The original hour.csv is 1,156,736 bytes "
                  "(1.157 MB), with 17,379 measured data rows and 17 fields. We downloaded it on 9 December 2026 "
                  "and pinned its SHA-256. The dataset is distributed under CC BY 4.0. "
                  + link(UCI, "UCI dataset and attribution") + "."),
        table([
            ["Source fields", "Type and analytical use"],
            ["instant, dteday, hr", "Integer record ID, calendar date and hour. Date/hour is the observation key."],
            ["season, yr, mnth, holiday, weekday, workingday", "Integer calendar codes. Date-derived year and month define strata. We check holiday, weekday and workday."],
            ["weathersit, temp, atemp, hum, windspeed", "Categorical weather code and four normalized decimals. The weather code defines the comparison groups."],
            ["casual, registered, cnt", "Integer hourly counts. Total must equal casual plus registered."],
        ], [193, 304]),
        paragraph("Processing workflow", "section"),
        workflow(),
    ]


def page_two(quality, benchmark, observed_where):
    parquet, csv_format = benchmark["parquet"], benchmark["csv"]
    size_saving = 100 * (1 - parquet["bytes"] / csv_format["bytes"])
    time_saving = 100 * (1 - parquet["median_ms"] / csv_format["median_ms"])
    return page_header(
        "METHODS / DATA QUALITY",
        "From source to comparable hours",
        "One typed Silver table supports the analysis, quality audit and format comparison.",
    ) + [
        paragraph("Quality findings", "section"),
        table([
            ["Observed issue", "Rows or slots", "Handling"],
            ["Absent calendar hours", f"{quality['missing_calendar_slots']} nominal slots, including "
             f"{quality['missing_workday_study_slots']} in workday study hours",
             f"Use observed hours only. The first missing study slot was "
             f"{quality['first_missing_workday_study_slot'][:16]}."],
            ["Zero recorded humidity", str(quality["zero_humidity_rows"]),
             f"Example {quality['first_zero_humidity'][:16]}. Preserve the records and leave humidity out of the estimator."],
            ["Sparse severe weather", str(quality["severe_weather_rows"]),
             f"Example {quality['first_severe_weather'][:16]}. Retain in Silver and exclude from this contrast."],
            ["Mist or cloud category", f"{quality['mist_cloud_rows']:,}",
             "Retain in Silver. Category 2 is outside the defined clear versus light-precipitation comparison."],
            ["Duplicate keys or invalid analytical rows", "0",
             "Reject a run if ID, hour-key, calendar or rental-count checks fail."],
        ], [129, 83, 285]),
        paragraph("Estimation", "section"),
        paragraph("Weather code 1 covers clear and partly cloudy hours. Code 3 covers light rain or snow and "
                  "related conditions. Within each period, use year × month × exact clock hour strata with both "
                  "codes observed. Average the clear and precipitation means over those strata using the same "
                  "weights, equal to each stratum’s share of matched precipitation hours."),
        paragraph("This targets the observed light-precipitation mix. The percentage difference divides the "
                  "adjusted precipitation-minus-clear mean by the adjusted clear mean. Gold also records "
                  "unadjusted means and counts on both sides of the common-support filter."),
        paragraph("Why DuckDB with Parquet", "section"),
        paragraph(f"We used the course DuckDB engine in one process. On {observed_where}, we alternated the same "
                  "Gold query over typed CSV and ZSTD Parquet representations of Silver. One warm-up per "
                  "format preceded seven measured queries per format, with one DuckDB thread and matching "
                  "results. Timings cover scans and aggregation on the local filesystem."),
        table([
            ["Silver format", "Bytes", "Median / observed range"],
            ["ZSTD Parquet", f"{parquet['bytes']:,}", timing(parquet)],
            ["Typed CSV", f"{csv_format['bytes']:,}", timing(csv_format)],
        ], [153, 102, 242]),
        paragraph(f"Parquet used {size_saving:.1f}% less storage. Its median was {abs(time_saving):.1f}% "
                  f"{'lower' if time_saving >= 0 else 'higher'} in this run. Keep Parquet for Silver and use "
                  "CSV for the six-row Gold export. The benchmark excludes source download, writes and S3 traffic.", "small"),
    ]


def timing(result):
    samples = result["samples_ms"]
    return f"{median(samples):.2f} ms / {min(samples):.2f}–{max(samples):.2f} ms"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def page_three(rows):
    results = [["Workday period", "Rider type", "Clear", "Light precip.", "Difference"]]
    for period in ("commute", "midday"):
        for rider in ("casual", "registered", "total"):
            row = rows[period, rider]
            results.append([
                period.capitalize(), rider.capitalize(),
                f"{float(row['adjusted_clear_mean']):.1f}",
                f"{float(row['adjusted_precip_mean']):.1f}",
                f"{float(row['adjusted_delta_pct']):+.1f}%",
            ])
    commute, midday = rows["commute", "total"], rows["midday", "total"]
    raw_commute, raw_midday = [
        100 * (float(row["crude_precip_mean"]) / float(row["crude_clear_mean"]) - 1)
        for row in (commute, midday)
    ]
    return page_header(
        "RESULTS / WASHINGTON, D.C., 2011–2012",
        "The relative drop is larger at midday",
        "Light-precipitation hours were associated with fewer observed rentals in both periods.",
    ) + [
        paragraph("Adjusted total rentals per observed hour", "section"),
        demand_chart(rows),
        paragraph("Adjusted rentals per hour by rider type", "section"),
        table(results, [122, 113, 78, 93, 91]),
        paragraph(
            f"Common support retained {commute['matched_precip_hours']} light-precipitation and "
            f"{int(commute['matched_clear_hours']):,} clear commute hours across {commute['shared_strata']} strata. "
            f"Midday retained {midday['matched_precip_hours']} precipitation and "
            f"{int(midday['matched_clear_hours']):,} clear hours across {midday['shared_strata']} strata. "
            "Every eligible light-precipitation hour fell in a shared stratum.", "small"
        ),
        paragraph("Interpretation", "section"),
        paragraph(f"The unadjusted total differences were {raw_commute:+.1f}% for commute and {raw_midday:+.1f}% "
                  "for midday. Standardizing the hour and calendar mix attenuated both relative differences. "
                  "The commute window lost more rentals per hour in absolute terms because its clear-weather "
                  "reference demand was much higher."),
        paragraph("The aggregate records cover one system and two historical years. Temperature, events, "
                  "capacity and unrecorded hours can still affect the comparison. The differences are descriptive. "
                  "Hour-to-hour dependence and sparse weather strata would matter for statistical inference."),
    ]


def page_four(manifest, verified, evidence_path):
    onyxia = bool(manifest.get("namespace") and manifest.get("processed_s3_uri"))
    evidence_rows = [["Evidence", "What it shows"]]
    for number, detail in (
        ("01", "S3 listing with the original raw CSV, Silver, Gold, validation outputs and completion marker."),
        ("02", "UCI download, S3 upload/read-back and DuckDB Bronze, Silver and Gold stages."),
        ("03", "Independent Python verification, DuckDB format timings and the total-rental results."),
    ):
        name = EVIDENCE_FILES[number]
        evidence_file = evidence_path / name
        label = link(f"{REPOSITORY}/blob/main/evidence/{name}", name) if evidence_file.is_file() else f"{name} (pending)"
        evidence_rows.append([label, detail])
    status = (
        f"Onyxia namespace <b>{escape(manifest['namespace'])}</b>. Run <b>{escape(manifest['run_id'])}</b> "
        f"started {escape(manifest['started_utc'])} at commit {escape(manifest['commit'])}."
        if onyxia else
        f"Local development run <b>{escape(manifest['run_id'])}</b> started "
        f"{escape(manifest['started_utc'])} at commit {escape(manifest['commit'])}. "
        "Onyxia execution and its timestamped screenshots are pending."
    )
    return page_header(
        "VERIFICATION / SCALE",
        "Reproducibility and a 100× dataset",
        "The publication marker binds the input, outputs and execution trace to one run.",
    ) + [
        paragraph("Independent verification", "section"),
        paragraph(f"A second implementation uses only Python’s standard library. It reads Bronze with csv.DictReader, "
                  "rebuilds the workday flag and hour strata, and uses exact fractions for the rates. "
                  f"It checked all {verified['numeric_fields_checked']} numeric values across "
                  f"{verified['gold_rows']} Gold rows against DuckDB to the CSV rounding tolerance."),
        paragraph("Onyxia execution evidence", "section"),
        paragraph(status),
        table(evidence_rows, [240, 257]),
        paragraph("Capture commands and the expected screenshot names are documented in the repository. "
                  + link(f"{REPOSITORY}/tree/main/evidence", "Evidence directory") + ".", "small"),
        paragraph("At 100× the source size", "section"),
        paragraph("The same density would yield about 1.74 million rows and 116 MB of raw CSV. Replicating the "
                  "existing rows exactly multiplies counts and stratum weights by the same factor, so adjusted means "
                  "and percentages stay the same. Genuine new dates change the weather mix, common support and "
                  "potentially the estimated differences. Additional years would improve coverage but could "
                  "introduce changes in network size and rider behaviour."),
        paragraph("Keep the per-stratum counts and sums so they can be merged across batches. Store multiple "
                  "sized Parquet files per year or month and prune them by the reporting period. Stream "
                  "verification from object storage and remeasure execution and bytes transferred. A single "
                  "DuckDB service remains plausible at this size. Test Spark on Onyxia if memory, concurrency "
                  "or ingestion latency becomes a measured constraint."),
    ]


def run_inputs(local_run, onyxia_artifacts):
    local_manifest = read_json(local_run / "_SUCCESS.json")
    quality = read_json(local_run / "quality.json")
    verified = read_json(local_run / "verification.json")
    with (local_run / "weather_impact.csv").open(newline="", encoding="utf-8-sig") as file:
        rows = {(row["period"], row["rider_type"]): row for row in csv.DictReader(file)}
    manifest = local_manifest
    benchmark_path = local_run / "benchmark.json"
    if onyxia_artifacts:
        manifest = read_json(onyxia_artifacts / "_SUCCESS.json")
        benchmark_path = onyxia_artifacts / "benchmark.json"
        if not (manifest["namespace"] and manifest["processed_s3_uri"]):
            raise ValueError("Selected evidence does not describe an Onyxia S3 run")
        if manifest["raw_sha256"] != local_manifest["raw_sha256"]:
            raise ValueError("Onyxia used a different source CSV")
        if manifest["artifacts"]["weather_impact.csv"]["sha256"] != sha256(local_run / "weather_impact.csv"):
            raise ValueError("Onyxia and local Gold checksums differ")
    if manifest["artifacts"]["benchmark.json"]["sha256"] != sha256(benchmark_path):
        raise ValueError("Benchmark file SHA-256 does not match the manifest")
    return manifest, rows, quality, verified, read_json(benchmark_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="Local completed run directory")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--onyxia-artifacts", type=Path, help="Directory holding Onyxia _SUCCESS.json and benchmark.json")
    parser.add_argument("--evidence", type=Path, default=Path("evidence"))
    args = parser.parse_args()
    manifest, rows, quality, verified, benchmark = run_inputs(args.run, args.onyxia_artifacts)
    observed_where = "the Onyxia pod" if manifest.get("namespace") and manifest.get("processed_s3_uri") else "a local Windows workstation"
    pages = [
        page_one(), page_two(quality, benchmark, observed_where),
        page_three(rows), page_four(manifest, verified, args.evidence),
    ]
    content = []
    for index, page in enumerate(pages):
        if index:
            content.append(PageBreak())
        content.extend(page)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(
        str(args.output), pagesize=A4, leftMargin=49, rightMargin=49,
        topMargin=46, bottomMargin=58,
        title="Capital Bikeshare demand under light precipitation",
        author="Jerry WANG and Luana DEDUIT",
    )
    document.build(content, onFirstPage=footer, onLaterPages=footer)
    if document.page != 4:
        raise ValueError(f"Expected four pages, built {document.page}")


if __name__ == "__main__":
    main()
