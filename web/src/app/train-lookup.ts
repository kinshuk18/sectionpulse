import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, Forecast, TrainDetail, TrainSummary } from './api';
import { Headline } from './headline';
import { late } from './plain';
import { Stations } from './stations';

@Component({
  selector: 'app-train-lookup',
  imports: [FormsModule, DecimalPipe, PercentPipe],
  template: `
    <form class="filters card" (ngSubmit)="search()">
      <label>Train number or name
        <input name="q" [(ngModel)]="query" required minlength="2" placeholder="e.g. 12951" />
      </label>
      <button type="submit">Search</button>
    </form>
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }
    @if (results().length) {
      <ul class="results">
        @for (t of results(); track t.trainNo) {
          <li><button type="button" class="link" (click)="open(t.trainNo)">{{ t.trainNo }} {{ t.name }}</button></li>
        }
      </ul>
    }

    @if (detail(); as d) {
      <form class="filters card" (ngSubmit)="predict()">
        <h3>{{ d.train.trainNo }} {{ d.train.name }}</h3>
        <label>Run start date <input type="date" name="runDate" [(ngModel)]="runDate" required /></label>
        <label>Last stop passed
          <select name="current" [(ngModel)]="current" (ngModelChange)="clampTarget()">
            @for (s of d.stops; track s.stationNo) {
              @if (s.stationNo < d.train.stopCount) {
                <option [ngValue]="s.stationNo">{{ s.stationNo }}. {{ stations.label(s.code, s.name) }}</option>
              }
            }
          </select>
        </label>
        <label>Delay there (min) <input type="number" name="delay" [(ngModel)]="delay" min="-120" max="1440" required /></label>
        <label>Forecast at
          <select name="target" [(ngModel)]="target">
            @for (s of d.stops; track s.stationNo) {
              @if (s.stationNo > current) {
                <option [ngValue]="s.stationNo">{{ s.stationNo }}. {{ stations.label(s.code, s.name) }}</option>
              }
            }
          </select>
        </label>
        <button type="submit">Forecast</button>
      </form>

      @if (forecast(); as f) {
        <section class="card forecast" aria-live="polite">
          <h3>Delay at {{ f.targetStationCode ? stations.label(f.targetStationCode) : 'the chosen stop' }}</h3>
          <p class="big">
            Likely delay {{ late(f.p50) }}
            @if (f.p90 !== null) {
              <span>· Could be as high as {{ late(f.p90) }}</span>
            }
          </p>
          <p class="note"><strong>The forecast uses only what was known at that station.</strong></p>
          @if (f.source === 'fallback') {
            <p class="error">
              Model service unavailable. This is a fallback: the current delay carried forward, with P90 from history.
            </p>
          } @else {
            <p class="note">
              From the model.
              @if (headline.figures(); as h) {
                On test data the actual delay was at or below "could be as high as" in
                {{ h.test.p90_coverage_model_calibrated | percent: '1.2-2' }} of cases, against 90% aimed for.
              }
            </p>
          }
          <p class="big-ish">Simple guess (delay stays the same): {{ late(f.carryForward) }}</p>
          <p class="note">
            Usual delay at that station (median of {{ f.historyRuns }} runs):
            {{ f.historicalMedian === null ? 'not known' : late(f.historicalMedian) }}.
            @if (headline.figures(); as h) {
              On all test data the model was off by {{ h.test.mae_model_p50 | number: '1.2-2' }} min on average, against
              {{ h.test.mae_carry_forward | number: '1.2-2' }} min for the simple guess and
              {{ h.test.mae_historical_median | number: '1.2-2' }} min for the usual delay.
            }
          </p>
        </section>
      }

      <table>
        <thead>
          <tr><th>#</th><th>Station</th><th>Usual delay (median, min)</th><th>High delay (9 in 10 runs below, min)</th><th>Runs</th></tr>
        </thead>
        <tbody>
          @for (s of d.stops; track s.stationNo) {
            <tr>
              <td>{{ s.stationNo }}</td>
              <td>{{ stations.label(s.code, s.name) }}</td>
              <td>{{ s.medianDelay ?? '-' }}</td>
              <td>{{ s.p90Delay ?? '-' }}</td>
              <td>{{ s.historyRuns ?? 0 }}</td>
            </tr>
          }
        </tbody>
      </table>
      <p class="note">History covers 8 February to 30 November 2025.</p>
    }
  `,
})
export class TrainLookup {
  private readonly api = inject(Api);
  readonly stations = inject(Stations);
  query = '';
  runDate = '2026-02-07';
  current = 1;
  target = 2;
  delay = 0;
  readonly late = late;
  readonly headline = inject(Headline);
  readonly results = signal<TrainSummary[]>([]);
  readonly detail = signal<TrainDetail | null>(null);
  readonly forecast = signal<Forecast | null>(null);
  readonly message = signal('');

  search(): void {
    this.message.set('');
    this.api.searchTrains(this.query.trim()).subscribe({
      next: (r) => {
        this.results.set(r);
        if (!r.length) this.message.set('No train found.');
      },
      error: () => this.message.set('Enter at least two letters or digits.'),
    });
  }

  open(trainNo: string): void {
    this.forecast.set(null);
    this.message.set('');
    this.api.train(trainNo).subscribe({
      next: (d) => {
        this.current = 1;
        this.target = d.train.stopCount;
        this.detail.set(d);
        this.results.set([]);
      },
      error: () => this.message.set('Could not load the train.'),
    });
  }

  clampTarget(): void {
    const last = this.detail()?.train.stopCount ?? 2;
    if (this.target <= this.current) this.target = last;
  }

  predict(): void {
    const d = this.detail();
    if (!d) return;
    this.message.set('');
    this.forecast.set(null);
    this.api
      .forecast({
        trainNo: d.train.trainNo,
        runDate: this.runDate,
        observed: [{ stationNo: this.current, delayMin: this.delay }],
        targetStationNo: this.target,
      })
      .subscribe({
        next: (f) => this.forecast.set(f),
        error: () => this.message.set('Check the date, delay and stops.'),
      });
  }
}
