import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, Bottleneck, DayPoint, RankingFilter } from './api';
import { Auth } from './auth';
import { BottleneckMap, drawable } from './bottleneck-map';
import { DEMO } from './mode';
import { SectionCard } from './section-card';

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
      <label>Min days <input type="number" name="minDays" [(ngModel)]="filter.minDays" [min]="demo ? 90 : 1" max="400" /></label>
      <label>Rows <input type="number" name="limit" [(ngModel)]="filter.limit" min="1" max="500" /></label>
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
      <button type="submit" [disabled]="busy()">Apply</button>
      @if (auth.role() === 'CONTROLLER') {
        <button type="button" (click)="refresh()" [disabled]="busy()">Refresh ranking data</button>
      }
    </form>
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }

    <app-bottleneck-map [sections]="rows()" [selected]="selected()?.sectionId ?? null" (picked)="select($event)" />
    <p class="note">
      Lines join the two stations directly; they are not track geometry.
      {{ missing() }} of {{ rows().length }} listed sections have no coordinates and are not drawn.
      @if (hidden()) {
        Also hidden for having under 100 train runs: {{ hidden() }}.
      }
      Persistence is the share of days on which the section added delay. It says nothing about causes.
      @if (demo) {
        Sections whose figures look like timetable or source-data artefacts are left out. This snapshot holds the
        top 500 of the rest with 90+ days and 100+ train runs, over February 2025 to February 2026.
      } @else {
        Sections whose figures look like timetable or source-data artefacts are listed separately.
      }
    </p>

    @if (selected(); as s) {
      <section class="card">
        <h3>{{ s.fromName ?? s.fromCode }} → {{ s.toName ?? s.toCode }}</h3>
        <app-section-card [from]="s.fromCode" [to]="s.toCode" />
        <h3>{{ s.fromCode }} → {{ s.toCode }}: mean minutes added by month</h3>
        @for (m of months(); track m.month) {
          <div class="bar-row">
            <span>{{ m.month }}</span>
            <span class="bar" [class.negative]="m.mean < 0" [style.width.px]="barWidth(m.mean)"></span>
            <span>{{ m.mean | number: '1.1-1' }} min (n={{ m.observations }})</span>
          </div>
        }
        <p class="note">The monthly figures include runs for which this section ends the journey.</p>
      </section>
    }

    <table>
      <thead>
        <tr>
          <th>#</th><th>Section</th>@if (!demo) {<th>Zone</th>}<th>Persistence</th><th>Mean added (min)</th>
          <th>Days</th><th>Observations</th>@if (!demo) {<th>Cluster</th><th>Flag</th>}
        </tr>
      </thead>
      <tbody>
        @for (s of rows(); track s.sectionId; let i = $index) {
          <tr [class.selected]="selected()?.sectionId === s.sectionId">
            <td>{{ i + 1 }}</td>
            <td>
              <button type="button" class="link" (click)="select(s)">{{ s.fromCode }} → {{ s.toCode }}</button>
              <div class="note">{{ s.fromName }} → {{ s.toName }}</div>
            </td>
            @if (!demo) {
              <td>{{ s.zone }}</td>
            }
            <td>{{ s.persistence | percent: '1.0-1' }}</td>
            <td>{{ s.meanDelayAdded | number: '1.1-1' }}</td>
            <td>{{ s.days }}</td>
            <td>{{ s.observations }}</td>
            @if (!demo) {
              <td>{{ s.cluster ?? '-' }}</td>
            }
            @if (!demo) {
              <td>{{ s.artefact ?? '-' }}</td>
            }
          </tr>
        } @empty {
          <tr><td colspan="9">{{ busy() ? 'Loading…' : 'No sections match.' }}</td></tr>
        }
      </tbody>
    </table>
  `,
})
export class Dashboard {
  private readonly api = inject(Api);
  readonly auth = inject(Auth);
  readonly demo = DEMO;

  filter: RankingFilter = { from: '2025-02', to: '2026-02', zone: '', minDays: DEMO ? SMALL_SAMPLE.days : 30, limit: 50, flagged: false };
  hideSmall = true;
  readonly hidden = signal(0);
  readonly zones = signal<string[]>([]);
  readonly rows = signal<Bottleneck[]>([]);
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
    this.api.bottlenecks({ ...this.filter, minDays }).subscribe({
      next: (all) => {
        const rows = this.hideSmall ? all.filter((s) => s.observations >= SMALL_SAMPLE.trainRuns) : all;
        this.hidden.set(all.length - rows.length);
        this.rows.set(rows);
        this.busy.set(false);
      },
      error: (e) => {
        this.rows.set([]);
        this.busy.set(false);
        this.message.set(e.status === 400 ? 'Check the filter values.' : 'Could not load the ranking.');
      },
    });
  }

  select(s: Bottleneck): void {
    this.selected.set(s);
    this.days.set([]);
    this.api.series(s.sectionId).subscribe({
      next: (series) => {
        if (this.selected()?.sectionId === series.sectionId) this.days.set(series.days);
      },
      error: () => this.message.set('Could not load the section history.'),
    });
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
