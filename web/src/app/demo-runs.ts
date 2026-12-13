import { DecimalPipe, PercentPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { late } from './plain';
import { Stations } from './stations';

export interface DemoRun {
  date: string;
  trainNo: string;
  name: string | null;
  current: [stationNo: number, code: string, delay: number];
  stops: [stationNo: number, code: string, p50: number, p90: number, actual: number][];
}

export interface DemoForecasts {
  testPeriod: string;
  test: {
    n: number;
    mae_model_p50: number;
    mae_carry_forward: number;
    mae_historical_median: number;
    p90_coverage_model_calibrated: number;
  };
  runs: DemoRun[];
}

/** Earliest run first (then train number), so the page opens on a run picked by date, not by result. */
export function byDate(runs: DemoRun[]): DemoRun[] {
  return [...runs].sort((a, b) => a.date.localeCompare(b.date) || a.trainNo.localeCompare(b.trainNo));
}

/** Stops whose reported delay was at or below the "could be as high as" figure. */
export function withinRange(run: DemoRun): { within: number; total: number } {
  return { within: run.stops.filter((s) => s[4] <= s[3]).length, total: run.stops.length };
}

/** Stops where the likely delay was nearer the actual than "the delay stays the same". */
export function closerThanGuess(run: DemoRun): { closer: number; total: number } {
  const guess = run.current[2];
  const closer = run.stops.filter((s) => Math.abs(s[2] - s[4]) < Math.abs(guess - s[4])).length;
  return { closer, total: run.stops.length };
}

export function matching(runs: DemoRun[], query: string): DemoRun[] {
  const q = query.trim().toLowerCase();
  return q ? runs.filter((r) => `${r.trainNo} ${r.name ?? ''}`.toLowerCase().includes(q)) : runs;
}

@Component({
  selector: 'app-demo-runs',
  imports: [FormsModule, DecimalPipe, PercentPipe],
  template: `
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }
    @if (data(); as d) {
      <section class="card">
        <h3>Forecasts against what happened</h3>
        <p>
          {{ d.runs.length }} train runs picked at random from the test period, January to 7 February 2026, which
          the model never saw. Each was forecast from one stop it had passed; the table shows the delay it then
          reported.
        </p>
        <p class="note">
          One run here can be far from the overall figures, which are shown beside each run below.
        </p>
        <p class="note">
          <strong>The forecast uses only what was known at that station.</strong> Later delays were not used to make
          it. The page opens on the earliest run by date; the list is in date order.
        </p>
      </section>
      <form class="filters card">
        <label>Train number or name
          <input name="q" [ngModel]="query()" (ngModelChange)="search($event)" placeholder="filter the list" />
        </label>
        <label>Run
          <select name="run" [ngModel]="run()" (ngModelChange)="picked.set($event)">
            @for (r of found(); track r.date + r.trainNo) {
              <option [ngValue]="r">{{ r.date }} · {{ r.trainNo }} {{ r.name }}</option>
            }
          </select>
        </label>
        @if (!found().length) {
          <span class="note">No run in this sample matches.</span>
        }
      </form>
      @if (run(); as r) {
        <section class="card forecast">
          <h3>{{ r.trainNo }} {{ r.name }}, run of {{ r.date }}</h3>
          <p>
            Forecast made at {{ stations.label(r.current[1]) }} (stop {{ r.current[0] }}), where the train was
            {{ r.current[2] < 0 ? late(r.current[2]) : r.current[2] + ' min late' }}.
          </p>
          @if (range(); as k) {
            <p class="big-ish">
              <strong>This run: {{ k.within }} of {{ k.total }} stops fell within the range.</strong>
              All {{ d.test.n | number }} test forecasts: {{ d.test.p90_coverage_model_calibrated | percent: '1.2-2' }}
              within the range (target 90%).
            </p>
          }
          @if (closer(); as k) {
            <p class="big-ish">
              <strong>Our estimate was closer than the simple guess at {{ k.closer }} of {{ k.total }} stops.</strong>
              All test forecasts: off by {{ d.test.mae_model_p50 | number: '1.2-2' }} min on average, against
              {{ d.test.mae_carry_forward | number: '1.2-2' }} min for the simple guess.
            </p>
          }
          <table>
            <thead>
              <tr><th>Stop</th><th>Likely delay</th><th>Could be as high as</th><th>Simple guess (delay stays the same)</th><th>Actual</th></tr>
            </thead>
            <tbody>
              @for (s of r.stops; track s[0]) {
                <tr>
                  <td>{{ s[0] }}. {{ stations.label(s[1]) }}</td>
                  <td [class.early]="s[2] < -0.5">{{ late(s[2]) }}</td>
                  <td [class.early]="s[3] < -0.5">{{ late(s[3]) }}</td>
                  <td [class.early]="r.current[2] < 0">{{ late(r.current[2]) }}</td>
                  <td [class.over]="s[4] > s[3]" [class.early]="s[4] < 0">{{ late(s[4]) }}{{ s[4] > s[3] ? ' ▲' : '' }}</td>
                </tr>
              }
            </tbody>
          </table>
          <p class="legend-line">
            Figures are minutes late; "early" means ahead of time. The simple guess assumes the delay at the last
            stop passed stays the same. <span class="over">▲</span> = actual was worse than our upper estimate
            ("could be as high as"). Within the range means the actual was at or below that upper estimate.
          </p>
        </section>
      }
    } @else if (!message()) {
      <p class="note">Loading…</p>
    }
  `,
})
export class DemoRuns {
  readonly stations = inject(Stations);
  readonly data = signal<DemoForecasts | null>(null);
  readonly query = signal('');
  readonly picked = signal<DemoRun | null>(null);
  readonly message = signal('');
  readonly found = computed(() => matching(byDate(this.data()?.runs ?? []), this.query()));
  readonly run = computed(() => {
    const picked = this.picked();
    return picked && this.found().includes(picked) ? picked : (this.found()[0] ?? null);
  });

  readonly late = late;
  readonly closer = computed(() => {
    const r = this.run();
    return r ? closerThanGuess(r) : null;
  });

  readonly range = computed(() => {
    const r = this.run();
    return r ? withinRange(r) : null;
  });

  constructor() {
    inject(HttpClient)
      .get<DemoForecasts>('demo/forecasts.json')
      .subscribe({
        next: (d) => this.data.set(d),
        error: () => this.message.set('Could not load the forecasts.'),
      });
  }

  search(q: string): void {
    this.query.set(q);
  }
}
