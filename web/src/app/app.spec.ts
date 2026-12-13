import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Auth, bearerInterceptor } from './auth';
import { drawable, lossColour } from './bottleneck-map';
import { Dashboard, monthly } from './dashboard';
import { bars, SectionCard } from './section-card';
import { TrainLookup } from './train-lookup';

const later = () => new Date(Date.now() + 3_600_000).toISOString();

function configure() {
  sessionStorage.clear();
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      provideHttpClient(withInterceptors([bearerInterceptor])),
      provideHttpClientTesting(),
    ],
  });
  return TestBed.inject(HttpTestingController);
}

describe('auth', () => {
  it('sends the token to our API only, and signs out on 401', () => {
    const http = configure();
    const auth = TestBed.inject(Auth);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    auth.login('viewer', 'pw').subscribe();
    const login = http.expectOne('/api/auth/login');
    expect(login.request.headers.has('Authorization')).toBe(false);
    login.flush({ token: 't1', role: 'VIEWER', expiresAt: later() });

    const client = TestBed.inject(HttpClient);
    client.get('https://example.org/x').subscribe();
    expect(http.expectOne('https://example.org/x').request.headers.has('Authorization')).toBe(false);

    client.get('/api/zones').subscribe({ error: () => {} });
    const call = http.expectOne('/api/zones');
    expect(call.request.headers.get('Authorization')).toBe('Bearer t1');
    call.flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(auth.token()).toBeNull();
    expect(navigate).toHaveBeenCalledWith(['/login']);
  });
});

describe('helpers', () => {
  it('colours by minutes lost per train and needs both ends to draw', () => {
    expect(lossColour(25)).not.toBe(lossColour(5));
    expect(lossColour(12)).toBe(lossColour(19.9));
    expect(drawable({ fromLat: 1, fromLon: 2, toLat: null, toLon: 3 } as never)).toBe(false);
  });

  it('weights the monthly mean by observations', () => {
    const days = [
      { date: '2025-05-01', observations: 1, sumDelayAdded: 10 },
      { date: '2025-05-02', observations: 3, sumDelayAdded: 2 },
    ];
    expect(monthly(days)).toEqual([{ month: '2025-05', mean: 3, observations: 4 }]);
  });
});

describe('dashboard', () => {
  it('lists sections with their sample size and counts those it cannot draw', async () => {
    const http = configure();
    const fixture = TestBed.createComponent(Dashboard);
    http.expectOne('/api/zones').flush(['CR']);
    http.expectOne((r) => r.url === '/api/bottlenecks').flush([
      {
        sectionId: 1, fromCode: 'AAA', toCode: 'BBB', fromName: 'A', toName: 'B', zone: 'CR',
        fromLat: null, fromLon: null, toLat: null, toLon: null,
        days: 100, observations: 180, persistence: 1, meanDelayAdded: 5, cluster: null, artefact: null,
      },
      {
        sectionId: 2, fromCode: 'CCC', toCode: 'DDD', fromName: 'C', toName: 'D', zone: 'CR',
        fromLat: null, fromLon: null, toLat: null, toLon: null,
        days: 95, observations: 99, persistence: 1, meanDelayAdded: 5, cluster: null, artefact: null,
      },
    ]);
    await fixture.whenStable();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('A (AAA) → B (BBB)');
    expect(text).toContain('180');
    expect(text).not.toContain('(CCC)');
    expect(text).toContain('under 100 train runs: 1.');
    expect(text).toContain('1 of 1 listed stretches have no map position');
    expect(text).not.toContain('Refresh ranking data');

    const view = fixture.componentInstance;
    view.filter.flagged = true;
    view.load();
    const call = http.expectOne((r) => r.url === '/api/bottlenecks');
    expect(call.request.params.get('flagged')).toBe('true');
  });
});

describe('train lookup', () => {
  it('says when a forecast is only the fallback', async () => {
    const http = configure();
    const fixture = TestBed.createComponent(TrainLookup);
    const view = fixture.componentInstance;
    view.open('00961');
    http.expectOne('/api/trains/00961').flush({
      train: { trainNo: '00961', name: 'TEST', stopCount: 2 },
      stops: [
        { stationNo: 1, code: 'AAA', name: 'A', medianDelay: 0, p90Delay: 5, historyRuns: 40 },
        { stationNo: 2, code: 'BBB', name: 'B', medianDelay: 4, p90Delay: 25, historyRuns: 40 },
      ],
    });
    view.predict();
    const call = http.expectOne('/api/forecast');
    expect(call.request.body.targetStationNo).toBe(2);
    call.flush({
      source: 'fallback', p50: 7, p90: 25, carryForward: 7, historicalMedian: 4, historyRuns: 40,
      targetStationNo: 2, targetStationCode: 'BBB',
    });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('This is a fallback');
  });
});

describe('section card', () => {
  it('leaves a gap for a day without a train', () => {
    const chart = bars([
      { date: '2025-05-01', trainRuns: 1, minutesPerTrainRun: 10 },
      { date: '2025-05-03', trainRuns: 1, minutesPerTrainRun: -10 },
    ]);
    expect(chart.bars.map((b) => [b.x, b.lost])).toEqual([
      [0, true],
      [2, false],
    ]);
    expect(chart.width).toBe(3);
  });

  it('shows the sentence, or says why there is none', async () => {
    const http = configure();
    const fixture = TestBed.createComponent(SectionCard);
    fixture.componentRef.setInput('from', 'AAA');
    fixture.componentRef.setInput('to', 'BBB');
    TestBed.tick();
    http.expectOne('/api/insights/cards/AAA/BBB').flush({
      sentence: 'Between A and B, a train lost 5.0 minutes on average.',
      daily: [{ date: '2025-05-01', trainRuns: 2, minutesPerTrainRun: 5 }],
    });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('lost 5.0 minutes');
    expect(fixture.nativeElement.querySelectorAll('rect').length).toBe(1);

    fixture.componentRef.setInput('to', 'CCC');
    TestBed.tick();
    http.expectOne('/api/insights/cards/AAA/CCC').flush(null, { status: 404, statusText: 'Not Found' });
    await fixture.whenStable();
    expect(fixture.nativeElement.textContent).toContain('No summary for this section');
  });
});
