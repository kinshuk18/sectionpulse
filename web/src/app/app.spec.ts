import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Auth, bearerInterceptor } from './auth';
import { drawable, persistenceColour } from './bottleneck-map';
import { Dashboard, monthly } from './dashboard';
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
  it('colours by persistence and needs both ends to draw', () => {
    expect(persistenceColour(0.95)).not.toBe(persistenceColour(0.4));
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
        days: 40, observations: 80, persistence: 1, meanDelayAdded: 5, cluster: null, artefact: null,
      },
    ]);
    await fixture.whenStable();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('AAA → BBB');
    expect(text).toContain('80');
    expect(text).toContain('1 of 1 listed sections have no coordinates');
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
