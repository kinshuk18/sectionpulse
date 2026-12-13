import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Bottleneck } from './api';
import { Dashboard } from './dashboard';
import { byDate, closerThanGuess, DemoRun, withinRange } from './demo-runs';
import { late, plainText, rank, shortMonth } from './plain';
import { monthTicks } from './section-card';
import { stationLabel } from './stations';
import { Summary } from './summary';

function configure() {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  return TestBed.inject(HttpTestingController);
}

const stretch = (id: number, from: string, to: string, mean: number, runs: number, share: number): Bottleneck => ({
  sectionId: id, fromCode: from, toCode: to, fromName: from, toName: to, zone: null, fromLat: null, fromLon: null,
  toLat: null, toLon: null, days: 120, observations: runs, persistence: share, meanDelayAdded: mean, cluster: null,
  artefact: null,
});

describe('section cards: one open at a time', () => {
  it('summary: a second click or Close hides the card; opening another closes the first', async () => {
    const http = configure();
    const fixture = TestBed.createComponent(Summary);
    http.expectOne('/api/insights/concentration').flush({
      sections_adding_delay: 3, sections_making_up_half: 1987, total_train_runs: 30,
      top_10: { share: 0.5, train_runs: 20 }, top_20: { share: 0.6, train_runs: 30 },
      sections: [],
    });
    http.expectOne((r) => r.url === '/api/bottlenecks').flush([
      stretch(1, 'AAA', 'BBB', 60, 600, 0.5),
      stretch(2, 'CCC', 'DDD', 6, 1000, 0.9),
    ]);
    http.match(() => true).forEach((r) => r.flush(null, { status: 404, statusText: 'Not Found' }));
    await fixture.whenStable();
    const el: HTMLElement = fixture.nativeElement;
    const cards = () => el.querySelectorAll('app-section-card').length;
    const showButtons = () => [...el.querySelectorAll<HTMLButtonElement>('button.link')];

    expect(el.textContent).toContain('it takes about 2,000');
    expect(el.textContent).toContain('600'); // 60 min x 600 runs = 600 hours, ranked first

    showButtons()[0].click();
    await fixture.whenStable();
    expect(cards()).toBe(1);
    expect(showButtons()[0].textContent).toContain('Hide card');

    showButtons()[1].click(); // the other row: the first closes
    await fixture.whenStable();
    expect(cards()).toBe(1);
    expect(fixture.componentInstance.picked()).toBe(2);

    showButtons()[1].click(); // the same row again: closes
    await fixture.whenStable();
    expect(cards()).toBe(0);

    showButtons()[0].click();
    await fixture.whenStable();
    [...el.querySelectorAll<HTMLButtonElement>('.card-row button')].find((b) => b.textContent?.trim() === 'Close')!.click();
    await fixture.whenStable();
    expect(cards()).toBe(0);
  });

  it('map page: clicking the open stretch again, or Close, hides its details', () => {
    configure();
    const view = TestBed.createComponent(Dashboard).componentInstance;
    const a = { sectionId: 1, fromCode: 'AAA', toCode: 'BBB' } as Bottleneck;
    const b = { sectionId: 2, fromCode: 'CCC', toCode: 'DDD' } as Bottleneck;
    view.select(a);
    view.select(b);
    expect(view.selected()?.sectionId).toBe(2);
    view.select(b);
    expect(view.selected()).toBeNull();
    view.select(a);
    view.close();
    expect(view.selected()).toBeNull();
  });
});

describe('plain labels', () => {
  it('shows the full station name with the code in brackets', () => {
    expect(stationLabel({ KGP: 'Kharagpur Jn' }, 'KGP', 'KHARAGPUR JN')).toBe('Kharagpur Jn (KGP)');
    expect(stationLabel({}, 'SRC', 'SANTRAGACHI JN')).toBe('Santragachi Jn (SRC)');
    expect(stationLabel({}, 'XYZ')).toBe('XYZ');
  });

  it('opens on the earliest run and counts stops within the range', () => {
    const run = (date: string, trainNo: string): DemoRun => ({
      date, trainNo, name: null, current: [1, 'AAA', 5],
      stops: [
        [2, 'BBB', 5, 10, 10],
        [3, 'CCC', 6, 12, 13],
      ],
    });
    expect(byDate([run('2026-01-05', '1'), run('2026-01-02', '2')])[0].date).toBe('2026-01-02');
    expect(withinRange(run('2026-01-02', '2'))).toEqual({ within: 1, total: 2 });
  });

  it('counts stops where the estimate beat the simple guess', () => {
    const r: DemoRun = { date: '2026-01-02', trainNo: '1', name: null, current: [1, 'AAA', 5],
      stops: [[2, 'BBB', 9, 20, 10], [3, 'CCC', 0, 12, 6]] };
    expect(closerThanGuess(r)).toEqual({ closer: 1, total: 2 });
  });
});

describe('shared ranking and plain words', () => {
  const a = stretch(1, 'AAA', 'BBB', 60, 10, 0.9); // 10 hours, 60 per train, 90%
  const b = stretch(2, 'CCC', 'DDD', 10, 600, 0.5); // 100 hours
  const c = stretch(3, 'EEE', 'FFF', 30, 100, 0.7); // 50 hours
  it('sorts by total hours, minutes per train or share of days', () => {
    expect(rank([a, b, c], 'total').map((s) => s.sectionId)).toEqual([2, 3, 1]);
    expect(rank([a, b, c], 'perTrain').map((s) => s.sectionId)).toEqual([1, 3, 2]);
    expect(rank([a, b, c], 'share').map((s) => s.sectionId)).toEqual([1, 3, 2]);
  });
  it('writes early, short months and stretches', () => {
    expect(late(-3.4)).toBe('3 min early');
    expect(late(12.6)).toBe('13 min');
    expect(shortMonth('2025-02')).toBe('Feb 2025');
    expect(plainText('Across these 10 sections, most in December 2025; one Section.')).toBe(
      'Across these 10 stretches, most in Dec 2025; one Stretch.',
    );
  });
  it('puts a month label at the first of each month', () => {
    const t = monthTicks([{ date: '2025-02-01', trainRuns: 1, minutesPerTrainRun: 1 },
      { date: '2025-04-10', trainRuns: 1, minutesPerTrainRun: 1 }]);
    expect(t.map((x) => x.label)).toEqual(['Feb 2025', 'Mar 2025', 'Apr 2025']);
  });
});
