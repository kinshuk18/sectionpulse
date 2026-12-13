# SectionPulse: where trains lose time

**A demonstration built on public data. It is not an official railway system.**

## The problem
A train's delay often grows between one station and the next. Some stretches add delay day after day. Knowing **where** this happens is the first step to looking into it.

## What it shows
- **A map** of the stretches that most often add delay.
- **A card for each stretch:** one sentence with the average minutes lost, the share of days and the number of trains, plus a day-by-day chart.
- **How concentrated the loss is:** it is widely spread. The top 10 stretches hold only 1.6% of all added minutes, and the top 20 only 2.8%.
- **Months:** for the top 10 stretches, December 2025 was the worst (45.3 minutes per train) and April 2025 the lightest (19.8). This is a pattern, not a cause.
- **Railway zones:** a partial view only (see below).
- **A forecast** for a running train: a likely delay at a later station, and a higher figure it should usually stay within.

A "stretch" here means the run from one stop of a train to its next stop.

## What it does not claim
- **It does not say why** time is lost. The data has no record of causes.
- **It is not NTES or RTIS data.** It was collected from a public website by a third party, for February 2025 to February 2026, and has not been checked against railway records.
- **A large total is not the same as a fault.** A busy or long stretch collects more minutes.
- **Suspect figures are set aside, not proven wrong.** 1,066 stretches with contradictory figures are left out of these summaries. Passing that check does not prove a figure right.
- **The zone view is incomplete.** The old public station list gives no zone for many stations. 17,659 stretches are left out, and only 1 of the top 20 can be placed.
- **It is not ready for operational use.**

## How live locomotive GPS data (such as RTIS) would improve it
- **Exact location.** Frequent position reports would show where inside a stretch a train waited or slowed.
- **Trustworthy figures.** Official timings would remove most of the contradictions seen in the public data.
- **Live view.** Summaries and forecasts could update as trains move.
- **Causes, only with more records.** Position data alone does not explain delay. Joining it with control-office records could begin to.
