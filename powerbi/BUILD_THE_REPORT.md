# Build the Power BI report (about 30 minutes)

You'll need Power BI Desktop, a free download for Windows.

1. **Get Data → Text/CSV:** load `fact_conversations.csv` and `dim_date.csv`.
2. **Model view:** drag `fact_conversations[date_key]` onto `dim_date[date_key]` to create a many-to-one relationship.
3. **Table tools → Mark as date table:** select `dim_date` and use `date` as the date column.
4. **New measure:** paste each measure from `measures.dax`, one at a time.
5. **Page 1, Overview:**
   - Cards: Conversations, Answered Within 5 Min %, Completion Rate %, Median Wait (s).
   - Line chart: `dim_date[month]` × Conversations.
   - Line chart: `dim_date[month]` × Answered Within 5 Min %, with a constant line at 50% for the alert threshold.
   - Slicers: channel, age_band.
6. **Page 2, Who reaches out:**
   - Stacked bar: topic × Conversations.
   - Matrix: province × month, using **Conversations (Suppressed)**.
   - Donut: channel.
7. **Page 3, Data quality:** load `../output/reconciliation_crm_vs_conversations.csv` as a table visual showing the CRM-to-metric bridge.
8. **Format:** one colour per channel, titles that state the insight (for example "Waits doubled in March"), and the time basis in a subtitle.
9. **Save** as `youth_helpline_insights.pbix`, take a screenshot, and add both to this folder.
