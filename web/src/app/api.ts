import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

export interface Bottleneck {
  sectionId: number;
  fromCode: string;
  toCode: string;
  fromName: string | null;
  toName: string | null;
  zone: string | null;
  fromLat: number | null;
  fromLon: number | null;
  toLat: number | null;
  toLon: number | null;
  days: number;
  observations: number;
  persistence: number;
  meanDelayAdded: number;
  cluster: number | null;
  artefact: string | null;
}

export interface RankingFilter {
  from: string;
  to: string;
  zone: string;
  minDays: number;
  limit: number;
  flagged: boolean;
}

export interface DayPoint {
  date: string;
  observations: number;
  sumDelayAdded: number;
}

export interface Series {
  sectionId: number;
  days: DayPoint[];
}

export interface TrainSummary {
  trainNo: string;
  name: string | null;
  stopCount: number;
}

export interface Stop {
  stationNo: number;
  code: string;
  name: string | null;
  medianDelay: number | null;
  p90Delay: number | null;
  historyRuns: number | null;
}

export interface TrainDetail {
  train: TrainSummary;
  stops: Stop[];
}

export interface ForecastRequest {
  trainNo: string;
  runDate: string;
  observed: { stationNo: number; delayMin: number }[];
  targetStationNo: number;
}

export interface Forecast {
  source: 'model' | 'fallback';
  p50: number;
  p90: number | null;
  carryForward: number;
  historicalMedian: number | null;
  historyRuns: number;
  targetStationNo: number;
  targetStationCode: string | null;
}

@Injectable({ providedIn: 'root' })
export class Api {
  private readonly http = inject(HttpClient);

  bottlenecks(f: RankingFilter) {
    let params = new HttpParams()
      .set('from', f.from)
      .set('to', f.to)
      .set('minDays', f.minDays)
      .set('limit', f.limit)
      .set('flagged', f.flagged);
    if (f.zone) params = params.set('zone', f.zone);
    return this.http.get<Bottleneck[]>('/api/bottlenecks', { params });
  }

  zones() {
    return this.http.get<string[]>('/api/zones');
  }

  series(sectionId: number) {
    return this.http.get<Series>(`/api/sections/${sectionId}/series`);
  }

  searchTrains(q: string) {
    return this.http.get<TrainSummary[]>('/api/trains', { params: { q } });
  }

  train(trainNo: string) {
    return this.http.get<TrainDetail>(`/api/trains/${encodeURIComponent(trainNo)}`);
  }

  forecast(request: ForecastRequest) {
    return this.http.post<Forecast>('/api/forecast', request);
  }

  refresh() {
    return this.http.post<void>('/api/admin/refresh', null);
  }
}
