import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { Api, CardDay, SectionCardData } from './api';
import { shortMonth } from './plain';
import { Stations } from './stations';

/** A label at the first day of each month in the chart, as a share of the chart width. */
export function monthTicks(days: CardDay[]): { left: number; label: string }[] {
  if (!days.length) return [];
  const at = (iso: string) => Math.round(Date.parse(iso) / 86_400_000);
  const first = at(days[0].date);
  const width = at(days[days.length - 1].date) - first + 1;
  const ticks: { left: number; label: string }[] = [];
  const [y0, m0] = days[0].date.split('-').map(Number);
  for (let y = y0, m = m0; ; m === 12 ? ((m = 1), y++) : m++) {
    const iso = `${y}-${String(m).padStart(2, '0')}-01`;
    const x = at(iso) - first;
    if (x >= width) break;
    if (x >= 0) ticks.push({ left: (x / width) * 100, label: shortMonth(iso.slice(0, 7)) });
  }
  return ticks;
}

export const CHART_HEIGHT = 80;

/** One bar per calendar day, so that days without a train stay as gaps. */
export function bars(days: CardDay[]) {
  if (!days.length) return { bars: [], width: 1, zero: CHART_HEIGHT, max: 0, min: 0 };
  const at = (d: CardDay) => Math.round(Date.parse(d.date) / 86_400_000);
  const first = Math.min(...days.map(at));
  const values = days.map((d) => d.minutesPerTrainRun);
  const max = Math.max(0, ...values);
  const min = Math.min(0, ...values);
  const scale = CHART_HEIGHT / (max - min || 1);
  const zero = max * scale;
  return {
    bars: days.map((d) => ({
      x: at(d) - first,
      y: d.minutesPerTrainRun >= 0 ? zero - d.minutesPerTrainRun * scale : zero,
      height: Math.abs(d.minutesPerTrainRun) * scale,
      lost: d.minutesPerTrainRun >= 0,
      label: `${d.date}: ${d.minutesPerTrainRun.toFixed(1)} min, ${d.trainRuns} train runs`,
    })),
    width: Math.max(...days.map(at)) - first + 1,
    zero,
    max,
    min,
  };
}

@Component({
  selector: 'app-section-card',
  template: `
    @if (card(); as c) {
      <p class="sentence">{{ sentence() }}</p>
      <div class="chart">
        <span class="y-label">minutes lost per train</span>
        <div class="plot">
          <span class="y-tick top">{{ chart().max.toFixed(0) }}</span>
          @if (chart().min < 0 && chart().zero < 68) {
            <span class="y-tick bottom">{{ chart().min.toFixed(0) }}</span>
          }
          <!-- the svg is 90 px tall for 80 units, so a unit is 90 / 80 px -->
          <span class="zero" [style.top.px]="(chart().zero * 90) / 80"><span class="y-tick">0</span></span>
      <svg
        class="days"
        [attr.viewBox]="'0 0 ' + chart().width + ' 80'"
        preserveAspectRatio="none"
        role="img"
        aria-label="Minutes lost per train, day by day"
      >
        @for (b of chart().bars; track b.x) {
          <rect [attr.x]="b.x" [attr.y]="b.y" width="1" [attr.height]="b.height" [class.gain]="!b.lost">
            <title>{{ b.label }}</title>
          </rect>
        }
      </svg>
          <div class="x-axis">
            @for (t of ticks(); track t.label) {
              <span [style.left.%]="t.left">{{ t.label }}</span>
            }
          </div>
        </div>
      </div>
      <p class="note">
        Each bar is one day: average minutes lost per train, from {{ c.daily[0]?.date }} to
        {{ c.daily[c.daily.length - 1]?.date }}. Bars below the dashed zero line are days when trains made up
        time. A pattern, not a cause. Scraped public data, not official.
      </p>
    } @else if (message()) {
      <p class="note">{{ message() }}</p>
    }
  `,
})
export class SectionCard {
  readonly from = input.required<string>();
  readonly to = input.required<string>();
  private readonly api = inject(Api);
  readonly card = signal<SectionCardData | null>(null);
  readonly message = signal('');
  private readonly stations = inject(Stations);
  /** The sentence from the data, with the station names written out in full: "Between X and Y, ..." */
  readonly sentence = computed(() => {
    const text = this.card()?.sentence ?? '';
    const m = /^Between (.+?) and (.+?), /.exec(text);
    if (!m) return text;
    const from = this.stations.label(this.from(), m[1]);
    const to = this.stations.label(this.to(), m[2]);
    return `Between ${from} and ${to}, ` + text.slice(m[0].length);
  });
  readonly chart = computed(() => bars(this.card()?.daily ?? []));
  readonly ticks = computed(() => monthTicks(this.card()?.daily ?? []));

  constructor() {
    effect((onCleanup) => {
      this.card.set(null);
      this.message.set('Loading…');
      const call = this.api.card(this.from(), this.to()).subscribe({
        next: (c) => this.card.set(c),
        error: (e) =>
          this.message.set(
            e.status === 404
              ? 'No summary for this section: its figures are flagged as suspect, or there are too few observations.'
              : 'Could not load the summary.',
          ),
      });
      onCleanup(() => call.unsubscribe());
    });
  }
}
