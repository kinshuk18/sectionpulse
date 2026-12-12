import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, Bottleneck, DayPoint, RankingFilter } from './api';
import { Auth } from './auth';
import { BottleneckMap, drawable } from './bottleneck-map';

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

@Component({
  selector: 'app-dashboard',
  imports: [FormsModule, DecimalPipe, PercentPipe, BottleneckMap],
  template: `
    <form class="filters card" (ngSubmit)="load()">
      <label>From <input type="month" name="from" [(ngModel)]="filter.from" min="2025-02" max="2026-02" /></label>
      <label>To <input type="month" name="to" [(ngModel)]="filter.to" min="2025-02" max="2026-02" /></label>
      <label>Zone
        <select name="zone" [(ngModel)]="filter.zone">
          <option value="">All</option>
          @for (z of zones(); track z) {
            <option [value]="z">{{ z }}</option>
          }
        </select>
      </label>
      <label>Min days <input type="number" name="minDays" [(ngModel)]="filter.minDays" min="1" max="400" /></label>
      <label>Rows <input type="number" name="limit" [(ngModel)]="filter.limit" min="1" max="500" /></label>
      <label>List
        <select name="flagged" [(ngModel)]="filter.flagged">
          <option [ngValue]="false">Sections not flagged</option>
          <option [ngValue]="true">Likely artefacts only</option>
        </select>
      </label>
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
      Persistence is the share of days on which the section added delay. It says nothing about causes.
      Sections whose figures look like timetable or source-data artefacts are listed separately.
    </p>

    @if (selected(); as s) {
      <section class="card">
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
          <th>#</th><th>Section</th><th>Zone</th><th>Persistence</th><th>Mean added (min)</th>
          <th>Days</th><th>Observations</th><th>Cluster</th><th>Flag</th>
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
            <td>{{ s.zone }}</td>
            <td>{{ s.persistence | percent: '1.0-1' }}</td>
            <td>{{ s.meanDelayAdded | number: '1.1-1' }}</td>
            <td>{{ s.days }}</td>
            <td>{{ s.observations }}</td>
            <td>{{ s.cluster ?? '-' }}</td>
            <td>{{ s.artefact ?? '-' }}</td>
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

  filter: RankingFilter = { from: '2025-02', to: '2026-02', zone: '', minDays: 30, limit: 50, flagged: false };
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
    this.api.bottlenecks(this.filter).subscribe({
      next: (rows) => {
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
