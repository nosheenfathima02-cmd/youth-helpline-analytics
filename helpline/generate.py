"""SYNTHETIC data for a fictional youth helpline (no real organization, no real people, no free text).

Two systems that disagree, as in real life:
  data/raw/contacts.csv     contact platform: one row per connection (UTC timestamps, pseudonymous youth IDs)
  data/raw/crm_monthly.csv  CRM monthly conversation totals used in past reports (built on different rules)
"""
import csv, hashlib, math, random, datetime as dt
from pathlib import Path

CHANNELS = {"text": 0.52, "chat": 0.28, "phone": 0.20}
PROVINCES = {"ON": .39, "QC": .20, "BC": .13, "AB": .12, "MB": .035, "SK": .03, "NS": .026, "NB": .02,
             "NL": .013, "PE": .004, "YT": .001, "NT": .001, "NU": .001}
TOPICS = {"Anxiety/stress": .27, "Relationships": .16, "School": .14, "Family": .13, "Isolation": .1,
          "Identity": .06, "Body image": .05, "Grief": .04, "Other": .05}
AGES = {"13 and under": .18, "14-17": .44, "18-24": .28, "Unknown": .10}
SEASON = {1: 1.0, 2: 1.0, 3: 1.05, 4: 1.0, 5: 0.95, 6: 0.85, 7: 0.75, 8: 0.8, 9: 1.1, 10: 1.15, 11: 1.12, 12: 0.95}
HOUR_W = [3, 2, 1.5, 1, .6, .4, .4, .6, 1, 1.4, 1.6, 1.8, 2, 2, 2.2, 2.6, 3, 3.4, 3.8, 4.2, 4.6, 4.8, 4.4, 3.8]


def pick(rnd, d):
    return rnd.choices(list(d), list(d.values()))[0]


def youth_id(n):
    return "Y" + hashlib.sha256(f"youth-{n}".encode()).hexdigest()[:10]


def generate(out="data/raw", seed=2026, months=12):
    rnd = random.Random(seed)
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    start = dt.date(2025, 12, 1)
    rows, n = [], 0
    pool = [youth_id(i) for i in range(14000)]
    for m in range(months):
        first = dt.date(start.year + (start.month - 1 + m) // 12, (start.month - 1 + m) % 12 + 1, 1)
        nxt = dt.date(first.year + first.month // 12, first.month % 12 + 1, 1)
        days = (nxt - first).days
        trend = 1 + 0.012 * m
        base = int(2700 * SEASON[first.month] * trend)
        for _ in range(base):
            n += 1
            day = first + dt.timedelta(rnd.randrange(days))
            hour = rnd.choices(range(24), HOUR_W)[0]
            local = dt.datetime(day.year, day.month, day.day, hour, rnd.randrange(60), rnd.randrange(60))
            utc = local + dt.timedelta(hours=4 if 3 <= local.month <= 10 else 5)   # Toronto time -> UTC (simplified DST)
            ch = pick(rnd, CHANNELS)
            if m >= 6:                                                           # text keeps growing
                ch = "text" if rnd.random() < 0.08 else ch
            staffing_gap = first.month == 3                                        # short-staffed month
            wait = max(5, int(rnd.lognormvariate(math.log(150 if not staffing_gap else 330), 0.8)))
            if hour >= 22 or hour < 2:
                wait = int(wait * 1.3)
            done = rnd.random() > (0.08 + (0.06 if wait > 900 else 0))
            dur = round(max(2, rnd.gauss({"text": 34, "chat": 28, "phone": 22}[ch], 10)), 1) if done else round(rnd.uniform(0.5, 4), 1)
            yid = rnd.choice(pool)
            rows.append([f"C{n:07d}", yid, ch, utc.isoformat(timespec="seconds") + "Z", wait, dur,
                         pick(rnd, PROVINCES), rnd.choices(["en", "fr", "other"], [.76, .2, .04])[0],
                         pick(rnd, AGES), pick(rnd, TOPICS), "completed" if done else "disconnected"])
            if not done and rnd.random() < 0.45:                                 # youth reconnects soon after
                n += 1
                again = utc + dt.timedelta(minutes=rnd.randint(2, 25))
                r = list(rows[-1]); r[0] = f"C{n:07d}"; r[3] = again.isoformat(timespec="seconds") + "Z"
                r[4] = int(wait * 0.5); r[5] = round(max(2, rnd.gauss(30, 9)), 1); r[10] = "completed"
                rows.append(r)

    # Data-quality problems
    for r in rnd.sample(rows, 420):
        r[6] = rnd.choice(["", "Ontario", "on", "Qc", "B.C."])                    # unstandardized / missing province
    for i in range(300):                                                           # staff test contacts
        r = list(rnd.choice(rows)); r[0] = f"T{i:06d}"; r[1] = "TEST-STAFF"; rows.append(r)
    for r in rnd.sample(rows, 90):                                                 # duplicate exports
        rows.append(list(r))
    rnd.shuffle(rows)

    with open(out / "contacts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["contact_id", "youth_id", "channel", "started_at_utc", "wait_seconds", "duration_min", "province",
                    "language", "age_band", "topic", "outcome"])
        w.writerows(rows)

    # CRM totals: unique contact IDs, but counting every connection (incl. tests and reconnections) by UTC month
    seen, crm = set(), {}
    for r in rows:
        if r[0] in seen:
            continue
        seen.add(r[0])
        key = (r[3][:7], r[2])
        crm[key] = crm.get(key, 0) + 1
    with open(out / "crm_monthly.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["month", "channel", "crm_conversations"])
        for (mo, ch), v in sorted(crm.items()):
            if "2025-12" <= mo <= "2026-11":
                w.writerow([mo, ch, v])
    return out


if __name__ == "__main__":
    print("Synthetic data written to", generate())
