import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, Bottleneck, DayPoint, RankingFilter } from './api';
import { Auth } from './auth';
import { BottleneckMap, LOSS_BANDS, drawable } from './bottleneck-map';
import { DEMO } from './mode';
import { Ranking, SORT_OPTIONS, SortKey, rank, shortMonth, totalHours } from './plain';
import { SectionCard } from './section-card';
import { Stations } from './stations';

/** Mean minutes added per observation for each month, from the daily series. */
export function monthly(days: DayPoint[]): { month: string; mean: number; observations: number }[] {
  const byMonth = new Map<string, { sum: number; n: number }>();
  for (const d of days) {
    const m = d.date.slice(0, 7);
    const acc = byMonth.get(m) ?? { sum: 0, n: 0 };
    byMonth.set(m, { sum: acc.sum + d.sumDelayAdded, n: acc.n + d.observations });
  }
  return [...byMonth].map(([month, a]) => ({ month, mean: a.sum / a.n, observations: a.n }));
}

/** The same rule as the section card (card_rule in reports/officer_views.json). */
export const SMALL_SAMPLE = { days: 90, trainRuns: 100 };

@Component({
  selector: 'app-dashboard',
  imports: [FormsModule, DecimalPipe, PercentPipe, BottleneckMap, SectionCard],
  template: `
    <h2>Where do trains lose time?</h2>
    <p class="lead">
      Each line on the map joins two neighbouring stations. Its colour shows how many minutes a train lost there on
      average: the darker the line, the more time lost. Click a line, or a name in the list below, to see that
      stretch in detail.
    </p>

    <form class="filters card" (ngSubmit)="load()">
      @if (!demo) {
        <label>From <input type="month" name="from" [(ngModel)]="filter.from" min="2025-02" max="2026-02" /></label>
      }
      @if (!demo) {
        <label>To <input type="month" name="to" [(ngModel)]="filter.to" min="2025-02" max="2026-02" /></label>
      }
      @if (!demo) {
        <label>Zone
          <select name="zone" [(ngModel)]="filter.zone">
            <option value="">All</option>
            @for (z of zones(); track z) {
              <option [value]="z">{{ z }}</option>
            }
          </select>
        </label>
      }
      <label>Seen on at least … days
        <input type="number" name="minDays" [(ngModel)]="filter.minDays" [min]="demo ? 90 : 1" max="400" />
        <span class="help">Leaves out stretches with too few days of records to judge.</span>
      </label>
      <label>Sort by
        <select name="sortBy" [ngModel]="ranking.sortBy()" (ngModelChange)="sortBy($event)">
          @for (o of sortOptions; track o.key) {
            <option [value]="o.key">{{ o.label }}</option>
          }
        </select>
        <span class="help">The same order is used on the Summary page.</span>
      </label>
      <label>Show top … stretches
        <input type="number" name="limit" [(ngModel)]="filter.limit" min="1" max="500" />
      </label>
      @if (!demo) {
        <label>List
          <select name="flagged" [(ngModel)]="filter.flagged">
            <option [ngValue]="false">Sections not flagged</option>
            <option [ngValue]="true">Likely artefacts only</option>
          </select>
        </label>
      }
      @if (!demo) {
        <label class="check">
          <input type="checkbox" name="hideSmall" [(ngModel)]="hideSmall" /> Hide small samples (under 90 days or 100
          train runs)
        </label>
      }
      <button type="submit" [disabled]="busy()">Show</button>
      @if (auth.role() === 'CONTROLLER') {
        <button type="button" (click)="refresh()" [disabled]="busy()">Refresh ranking data</button>
      }
    </form>
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }

    <app-bottleneck-map [sections]="rows()" [selected]="selected()?.sectionId ?? null" (picked)="select($event)" />
    <div class="legend" aria-label="Colour key">
      <span>Average minutes lost per train:</span>
      @for (b of bands; track b.label) {
        <span class="key"><span class="swatch" [style.background]="b.colour"></span>{{ b.label }}</span>
      }
      <span class="key"><span class="swatch" style="background: #000"></span>selected</span>
    </div>
    <p class="note">
      Lines are drawn straight between the two stations; they do not follow the track.
      {{ missing() }} of {{ rows().length }} listed stretches have no map position and are not drawn.
      @if (hidden()) {
        Also hidden for having under 100 train runs: {{ hidden() }}.
      }
      "Days it lost time" is the share of days on which trains lost time on that stretch. It says nothing about causes.
      @if (demo) {
        Stretches whose figures look like timetable or source-data errors are left out. This copy holds the top 500 of
        the rest with 90+ days and 100+ train runs, over February 2025 to February 2026.
      } @else {
        Stretches whose figures look like timetable or source-data errors are listed separately.
      }
    </p>

    @if (selected(); as s) {
      <section class="card detail" id="section-detail">
        <div class="detail-head">
          <h3>{{ stations.label(s.fromCode, s.fromName) }} → {{ stations.label(s.toCode, s.toName) }}</h3>
          <button type="button" (click)="close()">Close</button>
        </div>
        <app-section-card [from]="s.fromCode" [to]="s.toCode" />
        <h4>Average minutes lost per train, by month</h4>
        @for (m of months(); track m.month) {
          <div class="bar-row">
            <span>{{ label(m.month) }}</span>
            <span class="bar" [class.negative]="m.mean < 0" [style.width.px]="barWidth(m.mean)"></span>
            <span>{{ m.mean | number: '1.1-1' }} min ({{ m.observations | number }} train runs)</span>
          </div>
        }
        <p class="note">The monthly figures include runs for which this stretch ends the journey.</p>
      </section>
    }

    <table>
      <thead>
        <tr>
          <th>#</th><th>Stretch (from → to)</th>@if (!demo) {<th>Zone</th>}<th>Total hours lost</th>
          <th>Minutes lost per train</th><th>Train runs</th><th class="secondary">Days it lost time</th><th class="secondary">Days seen</th>@if (!demo) {<th>Cluster</th><th>Flag</th>}
        </tr>
      </thead>
      <tbody>
        @for (s of rows(); track s.sectionId; let i = $index) {
          <tr [class.selected]="selected()?.sectionId === s.sectionId">
            <td>{{ i + 1 }}</td>
            <td>
              <button type="button" class="link" (click)="select(s)" [attr.aria-expanded]="selected()?.sectionId === s.sectionId">
                {{ stations.label(s.fromCode, s.fromName) }} → {{ stations.label(s.toCode, s.toName) }}
              </button>
            </td>
            @if (!demo) {
              <td>{{ s.zone }}</td>
            }
            <td>{{ hours(s) | number: '1.0-0' }}</td>
            <td>{{ s.meanDelayAdded | number: '1.1-1' }}</td>
            <td>{{ s.observations | number }}</td>
            <td class="secondary">{{ s.persistence | percent: '1.0-1' }}</td>
            <td class="secondary">{{ s.days }}</td>
            @if (!demo) {
              <td>{{ s.cluster ?? '-' }}</td>
            }
            @if (!demo) {
              <td>{{ s.artefact ?? '-' }}</td>
            }
          </tr>
        } @empty {
          <tr><td colspan="9">{{ busy() ? 'Loading…' : 'No stretches match.' }}</td></tr>
        }
      </tbody>
    </table>
  `,
})
export class Dashboard {
  private readonly api = inject(Api);
  readonly auth = inject(Auth);
  readonly stations = inject(Stations);
  readonly demo = DEMO;
  readonly bands = LOSS_BANDS;
  readonly ranking = inject(Ranking);
  readonly sortOptions = SORT_OPTIONS;
  readonly hours = totalHours;
  readonly label = shortMonth;
  /** Every stretch that passed the filters, before ranking and the top-N cut. */
  private readonly loaded = signal<Bottleneck[]>([]);
  private readonly shown = signal(50);

  filter: RankingFilter = { from: '2025-02', to: '2026-02', zone: '', minDays: DEMO ? SMALL_SAMPLE.days : 30, limit: 50, flagged: false };
  hideSmall = true;
  readonly hidden = signal(0);
  readonly zones = signal<string[]>([]);
  readonly rows = computed(() => rank(this.loaded(), this.ranking.sortBy()).slice(0, this.shown()));
  readonly selected = signal<Bottleneck | null>(null);
  readonly days = signal<DayPoint[]>([]);
  readonly busy = signal(false);
  readonly message = signal('');
  readonly missing = computed(() => this.rows().filter((s) => !drawable(s)).length);
  readonly months = computed(() => monthly(this.days()));

  constructor() {
    this.api.zones().subscribe({ next: (z) => this.zones.set(z), error: () => this.zones.set([]) });
    this.load();
  }

  load(): void {
    this.busy.set(true);
    this.message.set('');
    this.selected.set(null);
    const minDays = this.hideSmall ? Math.max(this.filter.minDays, SMALL_SAMPLE.days) : this.filter.minDays;
    // the API's ceiling, then the shared ranking and the top-N cut happen here
    this.api.bottlenecks({ ...this.filter, minDays, limit: 500, sort: this.ranking.sortBy() }).subscribe({
      next: (all) => {
        const rows = this.hideSmall ? all.filter((s) => s.observations >= SMALL_SAMPLE.trainRuns) : all;
        this.hidden.set(all.length - rows.length);
        this.loaded.set(rows);
        this.shown.set(this.filter.limit);
        this.busy.set(false);
      },
      error: (e) => {
        this.loaded.set([]);
        this.busy.set(false);
        this.message.set(e.status === 400 ? 'Check the filter values.' : 'Could not load the ranking.');
      },
    });
  }

  /** A new order asks the API again; the PL/SQL package sorts, so each order returns its own true top 500. */
  sortBy(key: SortKey): void {
    this.ranking.sortBy.set(key);
    this.load();
  }

  /** Opens the stretch, or closes it when it is already open. Only one is open at a time. */
  select(s: Bottleneck): void {
    if (this.selected()?.sectionId === s.sectionId) {
      this.close();
      return;
    }
    this.selected.set(s);
    // bring the details into view, which matters most after a click on the map
    setTimeout(() => document.getElementById('section-detail')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }));
    this.days.set([]);
    this.api.series(s.sectionId).subscribe({
      next: (series) => {
        if (this.selected()?.sectionId === series.sectionId) this.days.set(series.days);
      },
      error: () => this.message.set('Could not load the section history.'),
    });
  }

  close(): void {
    this.selected.set(null);
    this.days.set([]);
  }

  barWidth(mean: number): number {
    const max = Math.max(1, ...this.months().map((m) => Math.abs(m.mean)));
    return Math.round((Math.abs(mean) / max) * 240);
  }

  refresh(): void {
    this.busy.set(true);
    this.api.refresh().subscribe({
      next: () => this.load(),
      error: () => {
        this.busy.set(false);
        this.message.set('Refresh failed.');
      },
    });
  }
}
