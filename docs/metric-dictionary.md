# Metric Dictionary

One agreed definition per metric: a single source of truth for every report.

| Metric | Definition | Population | Time basis | Source | Known limitations |
|---|---|---|---|---|---|
| **Contact** | One connection on any channel (text, chat, phone) | All connections, excluding staff test contacts and duplicate exports | Local time (America/Toronto) of the connection | `silver.contacts` | A young person who reconnects creates more than one contact |
| **Conversation** | One or more contacts from the same young person, each within **30 minutes** of the previous one | Same as Contact | Local month of the **first** contact | `gold.conversations` | The 30-minute window is a business rule; review it annually |
| **Unique young people** | Distinct pseudonymous youth IDs | Conversations in the period | Period of the conversation | `gold.conversations` | Someone using two devices or channels may be counted twice |
| **Answered within 5 minutes (%)** | Conversations whose first wait was 300 seconds or less ÷ all conversations | All conversations | Month of the conversation | `gold.kpis_monthly` | Measures the first contact's wait only |
| **Median wait (s)** | Median of the first contact's wait time | All conversations | Month | `gold.kpis_monthly` | Approximate percentile (Spark `percentile_approx`) |
| **Completion rate (%)** | Conversations whose last contact ended as "completed" ÷ all conversations | All conversations | Month | `gold.kpis_monthly` | Depends on how the platform classifies disconnections |
| **Text share (%)** | Text conversations ÷ all conversations | All conversations | Month | `gold.kpis_by_channel` | The channel is the first contact's channel |

## Rules for shared reports
- **Small-cell suppression:** any count under 10 is shown as "<10" in reports shared outside the data team (grants, media, government). This protects young people in small communities.
- **No free text and no direct identifiers** leave the platform; youth IDs are pseudonymous hashes.
- **Report dates:** always state the time basis (local month) and the metric version.

## Changes from past reporting

The CRM's monthly totals differed from the conversation metric by 3% to 5% each month. The difference has three parts, and the bridge balances to zero in every month:
1. Staff **test contacts** were counted.
2. Months were cut at midnight **UTC** instead of local time.
3. **Reconnections** were counted as separate conversations.
