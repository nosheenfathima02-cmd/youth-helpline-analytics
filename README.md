# Youth Helpline Analytics: PySpark · SQL · Power BI

Reporting and data-quality work for a **fictional youth mental-health helpline**, using **synthetic data**. No real organization, people or conversations are involved.

It follows a typical analyst's monthly cycle: take raw data from two systems that disagree, clean and validate it, agree **one definition per metric**, reconcile against past reports, publish KPIs and a Power BI model, and write the story behind the numbers, all while protecting young people's privacy.

![Dashboard](docs/dashboard.png)

## What it does

| Step | How |
|---|---|
| **Bronze → Silver → Gold** (Databricks medallion pattern) | PySpark pipeline (`helpline/pipeline.py`) plus a Databricks notebook (`notebooks/`) |
| **Data quality** | Removed 90 duplicate exports and 300 staff test contacts; standardized 333 province values (e.g. "Ontario", "on", "B.C."); labelled 87 missing values as Unknown |
| **Metric definition** | A "conversation" groups reconnections within 30 minutes: 34,969 contacts became 33,754 conversations |
| **Time basis** | Converted UTC timestamps to Toronto local time (daylight saving handled), so monthly totals use the right month |
| **Reconciliation** | Bridged past CRM totals to the new metric (test contacts, timezone shift, merged reconnections). **Balances to zero in all 12 months**; variance −3.3% to −5.0% |
| **KPIs** | Monthly conversations, unique young people, median wait, % answered within 5 minutes, completion rate, by channel, age, province and topic |
| **Privacy** | Pseudonymous IDs only, no free text, and **small-cell suppression** (counts under 10 shown as "<10") in shared outputs |
| **Power BI** | Star schema (`fact_conversations`, `dim_date`), 11 DAX measures, step-by-step build guide |
| **Storytelling** | Auto-generated monthly insight note: what happened, why, why it matters, actions (`output/monthly_insights.md`) |
| **Documentation** | Metric dictionary with definitions, populations, time basis, sources and known limitations (`docs/metric-dictionary.md`) |

## Findings (synthetic year, Dec 2025 – Nov 2026)

- **March 2026: the median wait more than doubled** (366 s vs about 156 s), and only 40.9% of conversations were answered within 5 minutes, against about 79% normally. That is consistent with a staffing shortfall.
- **Volume follows the school calendar:** fall volumes run about 49% above summer.
- **Text** is the largest and growing channel (55% of conversations in November 2026).
- **Past CRM reports overstated conversations by 3–5% a month,** because they counted test contacts and reconnections, and cut months at UTC midnight.

## Run it

```bash
pip install pyspark==3.5.3 pandas setuptools      # Java 11+ required
python -m helpline.run --generate                  # synthetic data -> bronze/silver/gold -> output/ and powerbi/
python -m unittest discover -v                     # 4 Spark tests
```

## Layout

```
helpline/generate.py      synthetic contact-platform data and CRM totals (with realistic data problems)
helpline/pipeline.py      PySpark: bronze, silver (clean, conform, sessionize), gold (KPIs), reconciliation, suppression
helpline/report.py        monthly insight narrative and HTML dashboard
notebooks/                Databricks notebook version of the pipeline
powerbi/                  star-schema CSVs, measures.dax, BUILD_THE_REPORT.md
docs/metric-dictionary.md single source of truth for metric definitions
output/                   gold tables (CSV), data_quality.json, monthly_insights.md, dashboard.html
tests/                    Spark unit tests
```

## Author

Nousheen Fathima. Copyright, all rights reserved (see LICENSE).
