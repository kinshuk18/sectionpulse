import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { Api, Concentration, Months, SectionTotal, Zones } from './api';
import { DEMO } from './mode';
import { SectionCard } from './section-card';
import { Stations } from './stations';

@Component({
  selector: 'app-summary',
  imports: [DecimalPipe, PercentPipe, SectionCard],
  template: `
    <h2>Summary</h2>
    @if (concentration(); as c) {
      <p class="lead">
        Lost time is spread across many stretches: it takes about {{ about(c.sections_making_up_half) | number }}
        stretches to account for half of it.
      </p>
    }
    <p class="note">
      Only stretches not flagged as suspect are counted. These are patterns in scraped public data, not causes.
    </p>
    @if (message()) {
      <p class="error" role="alert">{{ message() }}</p>
    }

    @if (concentration(); as c) {
      <section class="card" id="concentration">
        <h3>Is the lost time in a few places, or spread out?</h3>
        <p class="big">
          The top 10 stretches hold {{ c.top_10.share | percent: '1.1-1' }} of the added minutes; the top 20 hold
          {{ c.top_20.share | percent: '1.1-1' }}.
        </p>
        <p>
          It takes {{ c.sections_making_up_half | number }} stretches to reach half, out of
          {{ c.sections_adding_delay | number }} that lose time on balance. Sample: top 10 =
          {{ c.top_10.train_runs | number }} train runs, top 20 = {{ c.top_20.train_runs | number }}, all =
          {{ c.total_train_runs | number }}.
        </p>
        <p class="note">
          <strong>Total lost</strong> adds up the minutes lost by every train over the year, so a busy stretch
          collects a large total. <strong>Minutes per train</strong> is that total divided by the number of train
          runs: how much one train lost there on average.
        </p>
        <table>
          <thead>
            <tr><th>Stretch (from → to)</th><th>Total lost</th><th>Minutes per train</th><th>Train runs</th></tr>
          </thead>
          <tbody>
            @for (s of c.sections; track s.from_code + s.to_code; let i = $index) {
              <tr [class.selected]="isPicked(s)">
                <td>
                  {{ i + 1 }}. {{ stations.label(s.from_code, s.from_name) }} → {{ stations.label(s.to_code, s.to_name) }}
                  <div>
                    <button type="button" class="link" (click)="toggle(s)" [attr.aria-expanded]="isPicked(s)">
                      {{ isPicked(s) ? 'Hide card' : 'Show card' }}
                    </button>
                  </div>
                </td>
                <td>{{ s.minutes / 60 | number: '1.0-0' }} hours<div class="note">{{ s.minutes | number }} min</div></td>
                <td>{{ s.minutes_per_train_run | number: '1.1-1' }}</td>
                <td>{{ s.train_runs | number }}</td>
              </tr>
              @if (isPicked(s)) {
                <tr class="card-row">
                  <td colspan="4">
                    <app-section-card [from]="s.from_code" [to]="s.to_code" />
                    <button type="button" (click)="picked.set(null)">Close</button>
                  </td>
                </tr>
              }
            }
          </tbody>
        </table>
      </section>
    }

    @if (months(); as m) {
      <section class="card" id="months">
        <h3>Which months are worst for the top 10 stretches? <span class="tag">{{ m.label }}</span></h3>
        <p class="big">{{ m.statement }}</p>
        @for (r of m.overall; track r.month) {
          <div class="bar-row">
            <span>{{ r.label }}</span>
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
                  <th>Section</th>
                  @for (r of m.overall; track r.month) {
                    <th>{{ r.month }}</th>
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
          {{ z.sections_included | number }} of {{ z.credible_sections | number }} sections are placed in a zone;
          <strong>{{ z.sections_left_out | number }} are left out</strong>. The placed ones hold
          {{ z.minutes_included_share | percent: '1.0-1' }} of the added minutes, so treat this as a partial view. Only {{ z.top_20_sections_included }} of the 20 sections with the most
          added minutes are in it.
        </p>
        <p class="note">
          Zones come from an old public station file. A busier or larger zone collects more total minutes, so
          compare minutes per train too.
        </p>
        <table>
          <thead>
            <tr>
              <th>#</th><th>Zone</th><th>Total lost</th><th>Minutes per train per section</th><th>Sections</th>
              <th>Largest section</th>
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
  readonly picked = signal<SectionTotal | null>(null);
  readonly message = signal('');

  constructor() {
    const error = () => this.message.set('Could not load the summary.');
    this.api.concentration().subscribe({ next: (c) => this.concentration.set(c), error });
    // no zone view in the public demo: the zones stay empty, so its block is not drawn
    if (!DEMO) this.api.zoneRanking().subscribe({ next: (z) => this.zones.set(z), error });
    this.api.months().subscribe({ next: (m) => this.months.set(m), error });
  }

  /** One card open at a time: opening another closes the first, and a second click closes it. */
  toggle(s: SectionTotal): void {
    this.picked.set(this.isPicked(s) ? null : s);
  }

  /** Rounded for the opening sentence, which says "about": 2,000 stays 2,000, 1,987 becomes 2,000. */
  about(n: number): number {
    const step = n >= 1000 ? 100 : 10;
    return Math.round(n / step) * step;
  }

  isPicked(s: SectionTotal): boolean {
    return this.picked()?.from_code === s.from_code && this.picked()?.to_code === s.to_code;
  }

  width(value: number, m: Months): number {
    const max = Math.max(1, ...m.overall.map((r) => r.minutes_per_train_run));
    return Math.round((Math.max(0, value) / max) * 240);
  }

  monthValue(s: Months['sections'][number], month: string): string {
    return s.months.find((r) => r.month === month)?.minutes_per_train_run.toFixed(1) ?? '-';
  }
}
