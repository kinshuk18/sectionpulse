import { DecimalPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

export interface DemoRun {
  date: string;
  trainNo: string;
  name: string | null;
  current: [stationNo: number, code: string, delay: number];
  stops: [stationNo: number, code: string, p50: number, p90: number, actual: number][];
}

export interface DemoForecasts {
  testPeriod: string;
  test: { n: number; mae_model_p50: number; mae_carry_forward: number };
  runs: DemoRun[];
}

export function matching(runs: DemoRun[], query: string): DemoRun[] {
  const q = query.trim().toLowerCase();
  return q ? runs.filter((r) => `${r.trainNo} ${r.name ?? ''}`.toLowerCase().includes(q)) : runs;
}

@Component({
  selector: 'app-demo-runs',
  imports: [FormsModule, DecimalPipe],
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
          On all {{ d.test.n | number }} test predictions the average error was
          {{ d.test.mae_model_p50 | number: '1.2-2' }} min, against
          {{ d.test.mae_carry_forward | number: '1.2-2' }} min for assuming the delay stays the same. The P90
          figure covered 89.6% of test cases, just under its 90% target. One run here can be far from that.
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
          <p>Forecast made at {{ r.current[1] }} (stop {{ r.current[0] }}), delay there {{ r.current[2] }} min.</p>
          <table>
            <thead>
              <tr><th>Stop</th><th>P50</th><th>P90</th><th>Actual</th></tr>
            </thead>
            <tbody>
              @for (s of r.stops; track s[0]) {
                <tr>
                  <td>{{ s[0] }}. {{ s[1] }}</td>
                  <td>{{ s[2] | number: '1.0-0' }}</td>
                  <td>{{ s[3] | number: '1.0-0' }}</td>
                  <td [class.over]="s[4] > s[3]">{{ s[4] }}{{ s[4] > s[3] ? ' ▲' : '' }}</td>
                </tr>
              }
            </tbody>
          </table>
          <p class="note">Delay in minutes. ▲ marks a reported delay above the P90 figure.</p>
        </section>
      }
    } @else if (!message()) {
      <p class="note">Loading…</p>
    }
  `,
})
export class DemoRuns {
  readonly data = signal<DemoForecasts | null>(null);
  readonly query = signal('');
  readonly picked = signal<DemoRun | null>(null);
  readonly message = signal('');
  readonly found = computed(() => matching(this.data()?.runs ?? [], this.query()));
  readonly run = computed(() => {
    const picked = this.picked();
    return picked && this.found().includes(picked) ? picked : (this.found()[0] ?? null);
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
