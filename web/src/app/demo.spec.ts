import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SectionCardData, Series } from './api';
import { DemoApi } from './demo-api';
import { matching } from './demo-runs';

describe('demo mode', () => {
  it('reads snapshot files, never the API', () => {
    TestBed.configureTestingModule({ providers: [DemoApi, provideHttpClient(), provideHttpClientTesting()] });
    const api = TestBed.inject(DemoApi);
    const http = TestBed.inject(HttpTestingController);

    let card: SectionCardData | undefined;
    api.card('AAA', 'BBB').subscribe((c) => (card = c));
    http.expectOne('demo/cards/AAA_BBB.json').flush({ sentence: 's', days: [[28, 3, 4.5]] });
    expect(card?.daily).toEqual([{ date: '2025-03-01', trainRuns: 3, minutesPerTrainRun: 4.5 }]);

    let series: Series | undefined;
    api.series(1).subscribe((s) => (series = s));
    http.expectOne('demo/series.json').flush({ '1': [['2025-02', 10, 50]] });
    expect(series?.days).toEqual([{ date: '2025-02-01', observations: 10, sumDelayAdded: 50 }]);
    http.verify();
  });

  it('filters runs by train number or name', () => {
    const runs = [
      { trainNo: '00001', name: 'ALPHA EXP' },
      { trainNo: '00002', name: null },
    ] as never[];
    expect(matching(runs, 'alpha').length).toBe(1);
    expect(matching(runs, '0000').length).toBe(2);
  });
});
