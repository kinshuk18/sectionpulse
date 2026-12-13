# Two-minute demonstration

**Public demo (no setup):** https://kinshuk18.github.io/sectionpulse/ is a read-only snapshot with no login, no zone view and past test runs in place of the live forecast. The full system (Oracle, secured API, monitoring) runs with `docker compose`; the script below is for that.

**Before starting:** run `docker compose up -d --build web` (starts only what the demo needs), open `http://localhost:4200`, sign in as `viewer` (the app opens on **Home**), and open the Summary page once so that it is loaded. The map background needs an internet connection.

## Click by click

| Time | Click | Say |
|---|---|---|
| 0:00 | Stay on **Home** | "One year of public train-running records. Not official railway data, and it records delays, not causes. This page says what each tab shows." |
| 0:15 | Click **Map** | "Each line joins two neighbouring stations. The darker the line, the more minutes a train lost there on average." |
| 0:25 | Click the first stretch in the list (**Jharsuguda Jn (JSG) → Rourkela (ROU)**), or its line on the map | "One sentence: on average a train lost 43.8 minutes here, on 100% of 365 days, from 3,100 train runs. The chart is the same, day by day. Close hides it." |
| 0:45 | Click **Summary** at the top | "Is the loss in a few places? No. The top 10 stretches hold only 1.6% of the added minutes, the top 20 only 2.8%." |
| 1:05 | Click **Show card** under the first stretch | "The largest total is Kharagpur to Santragachi: 40.7 minutes per train. It is a busy stretch, which adds to its total." |
| 1:20 | Scroll to **Which months are worst** | "For the top 10, December was the worst month. This is a pattern, not a cause." |
| 1:35 | Scroll to **Railway zones** | "This view is partial. Many stations have no zone in the public list, so only 1 of the top 20 stretches appears. I would not compare zones on it." |
| 1:50 | Stay | "With live locomotive GPS data such as RTIS we could see where inside a stretch a train waited. This tool shows where to look, not why." |

## Likely questions

**1. Is this official data?**
No. A third party collected it from a public website. It has not been checked against NTES or RTIS records.

**2. Why is time lost on these stretches?**
The data cannot say. It records delay, not causes. It shows where a closer look may be worthwhile.

**3. Does a high figure mean that section is badly run?**
No. Busy and long stretches collect more minutes, and timetable allowances affect the figures. It is a starting point for questions, not a judgement on any team or zone.

**4. How accurate is the forecast?**
On January to February 2026, which the model had not seen, it was off by 16.27 minutes on average, against 22.93 minutes for assuming the delay stays the same.

**5. What would you need to make this useful in operations?**
Official running data, ideally RTIS positions, checking against railway records, control-office records if causes are wanted, and security and load testing on proper servers.
