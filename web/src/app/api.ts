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
  /** Server-side order before the limit: share of days (default), total minutes or minutes per train. */
  sort?: 'share' | 'total' | 'perTrain';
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

export interface CardDay {
  date: string;
  trainRuns: number;
  minutesPerTrainRun: number;
}

export interface SectionCardData {
  sentence: string;
  daily: CardDay[];
}

// the summaries keep the field names of reports/officer_views.json
export interface SectionTotal {
  from_code: string;
  to_code: string;
  from_name: string;
  to_name: string;
  minutes: number;
  train_runs: number;
  minutes_per_train_run: number;
}

interface Share {
  share: number;
  train_runs: number;
}

export interface Concentration {
  sections_adding_delay: number;
  sections_making_up_half: number;
  total_train_runs: number;
  top_10: Share;
  top_20: Share;
  sections: SectionTotal[];
}

export interface Zones {
  station_match_rate: number;
  credible_sections: number;
  sections_included: number;
  sections_left_out: number;
  minutes_included_share: number;
  top_20_sections_included: number;
  zones: {
    zone: string;
    sections: number;
    minutes: number;
    minutes_per_train_run: number;
    top_sections: SectionTotal[];
  }[];
}

export interface MonthValue {
  month: string;
  train_runs: number;
  minutes_per_train_run: number;
}

export interface Months {
  label: string;
  statement: string;
  overall: (MonthValue & { label: string })[];
  sections: (SectionTotal & { months: MonthValue[] })[];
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
    if (f.sort) params = params.set('sort', f.sort);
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

  card(from: string, to: string) {
    return this.http.get<SectionCardData>(
      `/api/insights/cards/${encodeURIComponent(from)}/${encodeURIComponent(to)}`,
    );
  }

  concentration() {
    return this.http.get<Concentration>('/api/insights/concentration');
  }

  zoneRanking() {
    return this.http.get<Zones>('/api/insights/zones');
  }

  months() {
    return this.http.get<Months>('/api/insights/months');
  }

  refresh() {
    return this.http.post<void>('/api/admin/refresh', null);
  }
}
