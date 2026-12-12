// Read-mostly load through nginx, as a browser would. Run with: python -m scripts.load_test
import { check, sleep } from 'k6';
import http from 'k6/http';
import { Counter } from 'k6/metrics';

const BASE = __ENV.BASE_URL || 'http://web';
const USERS = Number(__ENV.USERS || 50);
const TRAINS = ['12951', '12301', '12621', '12002', '12839'];
const fallbacks = new Counter('forecast_fallbacks');
const ENDPOINTS = ['ranking', 'series', 'train', 'forecast'];

export const options = {
  scenarios: {
    browse: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '20s', target: USERS },
        { duration: __ENV.HOLD || '2m', target: USERS },
        { duration: '10s', target: 0 },
      ],
    },
  },
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
  // naming the tagged sub-metrics here is what puts them in the summary
  thresholds: Object.assign(
    { http_req_failed: ['rate<0.01'] },
    ...ENDPOINTS.map((e) => ({ [`http_req_duration{endpoint:${e}}`]: ['max>=0'] })),
  ),
};

export function setup() {
  // one login for the whole test: the API limits failed logins, and BCrypt is not what is measured
  const res = http.post(`${BASE}/api/auth/login`,
    JSON.stringify({ username: 'viewer', password: __ENV.VIEWER_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } });
  if (res.status !== 200) throw new Error(`login failed: ${res.status}`);
  const auth = { Authorization: `Bearer ${res.json('token')}` };
  const sections = http.get(`${BASE}/api/bottlenecks?limit=50`, { headers: auth }).json().map((s) => s.sectionId);
  const trains = TRAINS.map((no) => http.get(`${BASE}/api/trains/${no}`, { headers: auth }))
    .filter((r) => r.status === 200)
    .map((r) => ({ no: r.json('train.trainNo'), stops: r.json('stops').length }));
  if (!sections.length || !trains.length) throw new Error('no sections or trains to request');
  return { auth, sections, trains };
}

const pick = (list) => list[Math.floor(Math.random() * list.length)];

export default function (data) {
  const headers = data.auth;
  const roll = Math.random();
  let res;
  if (roll < 0.25) {
    res = http.get(`${BASE}/api/bottlenecks?limit=50`, { headers, tags: { endpoint: 'ranking', name: 'ranking' } });
  } else if (roll < 0.5) {
    res = http.get(`${BASE}/api/sections/${pick(data.sections)}/series`,
      { headers, tags: { endpoint: 'series', name: 'series' } });
  } else if (roll < 0.7) {
    res = http.get(`${BASE}/api/trains/${pick(data.trains).no}`,
      { headers, tags: { endpoint: 'train', name: 'train' } });
  } else {
    const train = pick(data.trains);
    const at = 1 + Math.floor(Math.random() * (train.stops - 1));
    res = http.post(`${BASE}/api/forecast`,
      JSON.stringify({ trainNo: train.no, runDate: '2026-01-05',
        observed: [{ stationNo: at, delayMin: Math.floor(Math.random() * 60) }] }),
      { headers: Object.assign({ 'Content-Type': 'application/json' }, headers),
        tags: { endpoint: 'forecast', name: 'forecast' } });
    if (res.status === 200 && res.json('source') === 'fallback') fallbacks.add(1);
  }
  check(res, { 'status is 200': (r) => r.status === 200 });
  sleep(1);
}

export function handleSummary(data) {
  return { '/out/summary.json': JSON.stringify(data) };
}
