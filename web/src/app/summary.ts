import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, Bottleneck, Concentration, Months, Zones } from './api';
import { SMALL_SAMPLE } from './dashboard';
import { Ranking, SORT_OPTIONS, SortKey, plainText, rank, shortMonth, totalHours } from './plain';
import { DEMO } from './mode';
import { SectionCard } from './section-card';
import { Stations } from './stations';

@Component({
  selector: 'app-summary',
  imports: [FormsModule, DecimalPipe, PercentPipe, SectionCard],
  template: `
    <h2>Summary</h2>
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }

    @if (concentration(); as c) {
      <section class="card" id="concentration">
        <p class="big">
          Lost time is spread across many stretches: it takes about {{ about(c.sections_making_up_half) | number }}
          stretches to account for half of it.
        </p>
        <p class="note details">
          <strong>Details:</strong> the top 10 stretches hold {{ c.top_10.share | percent: '1.1-1' }} of the added
          minutes and the top 20 hold {{ c.top_20.share | percent: '1.1-1' }}. Exactly
          {{ c.sections_making_up_half | number }} stretches reach half, out of {{ c.sections_adding_delay | number }}
          that lose time on balance. Train runs: top 10 = {{ c.top_10.train_runs | number }}, top 20 =
          {{ c.top_20.train_runs | number }}, all = {{ c.total_train_runs | number }}. Only stretches not flagged as
          suspect are counted. These are patterns in scraped public data, not causes.
        </p>
      </section>
    }

    <section class="card" id="ranking">
      <h3>Top {{ rows().length }} stretches</h3>
      <form class="filters">
        <label>Sort by
          <select name="sortBy" [ngModel]="ranking.sortBy()" (ngModelChange)="sortBy($event)">
            @for (o of sortOptions; track o.key) {
              <option [value]="o.key">{{ o.label }}</option>
            }
          </select>
          <span class="help">The same order is used on the Map page.</span>
        </label>
      </form>
      <p class="note">
        <strong>Total hours lost</strong> adds up the time lost by every train over the year, so a busy stretch
        collects a large total. <strong>Minutes lost per train</strong> is that total divided by the number of train
        runs. Stretches with at least 90 days and 100 train runs of records.
      </p>
      <table>
        <thead>
          <tr><th>Stretch (from → to)</th><th>Total hours lost</th><th>Minutes lost per train</th><th>Train runs</th>
            <th class="secondary">Days it lost time</th></tr>
        </thead>
        <tbody>
          @for (s of rows(); track s.sectionId; let i = $index) {
            <tr [class.selected]="picked() === s.sectionId">
              <td>
                {{ i + 1 }}. {{ stations.label(s.fromCode, s.fromName) }} → {{ stations.label(s.toCode, s.toName) }}
                <div>
                  <button type="button" class="link" (click)="toggle(s.sectionId)" [attr.aria-expanded]="picked() === s.sectionId">
                    {{ picked() === s.sectionId ? 'Hide card' : 'Show card' }}
                  </button>
                </div>
              </td>
              <td>{{ hours(s) | number: '1.0-0' }}</td>
              <td>{{ s.meanDelayAdded | number: '1.1-1' }}</td>
              <td>{{ s.observations | number }}</td>
              <td class="secondary">{{ s.persistence | percent: '1.0-1' }}</td>
            </tr>
            @if (picked() === s.sectionId) {
              <tr class="card-row">
                <td colspan="5">
                  <app-section-card [from]="s.fromCode" [to]="s.toCode" />
                  <button type="button" (click)="picked.set(null)">Close</button>
                </td>
              </tr>
            }
          } @empty {
            <tr><td colspan="5">Loading…</td></tr>
          }
        </tbody>
      </table>
    </section>

    @if (months(); as m) {
      <section class="card" id="months">
        <h3>Which months are worst for the top 10 stretches? <span class="tag">{{ m.label }}</span></h3>
        <p class="big-ish">{{ plain(m.statement) }}</p>
        @for (r of m.overall; track r.month) {
          <div class="bar-row">
            <span>{{ month(r.month) }}</span>
            <span class="bar" [style.width.px]="width(r.minutes_per_train_run, m)"></span>
            <span>{{ r.minutes_per_train_run | number: '1.1-1' }} min ({{ r.train_runs | number }} train runs)</span>
          </div>
        }
        <details>
          <summary>Each of the 10 stretches, month by month (minutes per train)</summary>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th>Stretch</th>
                  @for (r of m.overall; track r.month) {
                    <th>{{ month(r.month) }}</th>
                  }
                </tr>
              </thead>
              <tbody>
                @for (s of m.sections; track s.from_code + s.to_code) {
                  <tr>
                    <td>{{ stations.label(s.from_code, s.from_name) }} → {{ stations.label(s.to_code, s.to_name) }}</td>
                    @for (r of m.overall; track r.month) {
                      <td>{{ monthValue(s, r.month) }}</td>
                    }
                  </tr>
                }
              </tbody>
            </table>
          </div>
        </details>
      </section>
    }

    @if (zones(); as z) {
      <section class="card" id="zones">
        <h3>Railway zones</h3>
        <p>
          Station match: {{ z.station_match_rate | percent: '1.0-1' }} of stations.
          {{ z.sections_included | number }} of {{ z.credible_sections | number }} stretches are placed in a zone;
          <strong>{{ z.sections_left_out | number }} are left out</strong>. The placed ones hold
          {{ z.minutes_included_share | percent: '1.0-1' }} of the added minutes, so treat this as a partial view. Only {{ z.top_20_sections_included }} of the 20 stretches with the most
          added minutes are in it.
        </p>
        <p class="note">
          Zones come from an old public station file. A busier or larger zone collects more total minutes, so
          compare minutes per train too.
        </p>
        <table>
          <thead>
            <tr>
              <th>#</th><th>Zone</th><th>Total lost</th><th>Minutes per train per stretch</th><th>Stretches</th>
              <th>Largest stretch</th>
            </tr>
          </thead>
          <tbody>
            @for (r of z.zones; track r.zone; let i = $index) {
              <tr>
                <td>{{ i + 1 }}</td>
                <td>{{ r.zone }}</td>
                <td>{{ r.minutes / 60 | number: '1.0-0' }} hours<div class="note">{{ r.minutes | number }} min</div></td>
                <td>{{ r.minutes_per_train_run | number: '1.1-1' }}</td>
                <td>{{ r.sections | number }}</td>
                <td>
                  @if (r.top_sections[0]; as t) {
                    {{ stations.label(t.from_code, t.from_name) }} → {{ stations.label(t.to_code, t.to_name) }}
                  }
                </td>
              </tr>
            }
          </tbody>
        </table>
      </section>
    }
  `,
})
export class Summary {
  private readonly api = inject(Api);
  readonly stations = inject(Stations);
  readonly concentration = signal<Concentration | null>(null);
  readonly zones = signal<Zones | null>(null);
  readonly months = signal<Months | null>(null);
  readonly picked = signal<number | null>(null);
  readonly ranking = inject(Ranking);
  readonly sortOptions = SORT_OPTIONS;
  readonly hours = totalHours;
  readonly month = shortMonth;
  readonly plain = plainText;
  private readonly loaded = signal<Bottleneck[]>([]);
  /** The Map page's ranking with its default filters, top 20. */
  readonly rows = computed(() => rank(this.loaded(), this.ranking.sortBy()).slice(0, 20));
  readonly message = signal('');

  constructor() {
    const error = () => this.message.set('Could not load the summary.');
    this.api.concentration().subscribe({ next: (c) => this.concentration.set(c), error });
    // no zone view in the public demo: the zones stay empty, so its block is not drawn
    if (!DEMO) this.api.zoneRanking().subscribe({ next: (z) => this.zones.set(z), error });
    this.api.months().subscribe({ next: (m) => this.months.set(m), error });
    this.load();
  }

  /** The Map page's default filters, in the chosen order (the API re-sorts the package's top 500). */
  load(): void {
    this.api
      .bottlenecks({
        from: '2025-02', to: '2026-02', zone: '', minDays: SMALL_SAMPLE.days, limit: 500, flagged: false,
        sort: this.ranking.sortBy(),
      })
      .subscribe({
        next: (all) => this.loaded.set(all.filter((s) => s.observations >= SMALL_SAMPLE.trainRuns)),
        error: () => this.message.set('Could not load the ranking.'),
      });
  }

  sortBy(key: SortKey): void {
    this.ranking.sortBy.set(key);
    this.load();
  }

  /** One card open at a time: opening another closes the first, and a second click closes it. */
  toggle(id: number): void {
    this.picked.set(this.picked() === id ? null : id);
  }

  /** Rounded for the opening sentence, which says "about": 2,000 stays 2,000, 1,987 becomes 2,000. */
  about(n: number): number {
    const step = n >= 1000 ? 100 : 10;
    return Math.round(n / step) * step;
  }

  width(value: number, m: Months): number {
    const max = Math.max(1, ...m.overall.map((r) => r.minutes_per_train_run));
    return Math.round((Math.max(0, value) / max) * 240);
  }

  monthValue(s: Months['sections'][number], month: string): string {
    return s.months.find((r) => r.month === month)?.minutes_per_train_run.toFixed(1) ?? '-';
  }
}
