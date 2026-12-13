import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, of, shareReplay } from 'rxjs';
import { Api, Bottleneck, Concentration, Months, RankingFilter, SectionCardData, Series } from './api';

/** Day 0 of the daily series in the card files (scripts/export_demo.py). */
const FIRST_DAY = Date.parse('2025-02-01');

type MonthRow = [month: string, observations: number, sumDelayAdded: number];

interface CardFile {
  sentence: string;
  days: [day: number, trainRuns: number, minutesPerTrainRun: number][];
}

/**
 * The same calls as Api, answered from the snapshot files. The paths are relative, so they follow
 * the base href of the site. There are no zone calls: the demo has no zone view.
 */
@Injectable()
export class DemoApi extends Api {
  private readonly files = inject(HttpClient);
  private readonly ranking = this.files.get<Bottleneck[]>('demo/ranking.json').pipe(shareReplay(1));
  private readonly monthly = this.files.get<Record<string, MonthRow[]>>('demo/series.json').pipe(shareReplay(1));

  override zones() {
    return of<string[]>([]);
  }

  /** Every stretch in the snapshot that passes the day filter; the page ranks and cuts it. */
  override bottlenecks(f: RankingFilter) {
    return this.ranking.pipe(map((all) => all.filter((s) => s.days >= f.minDays)));
  }

  /** One entry per month, dated the 1st: the page only ever adds the days up by month. */
  override series(sectionId: number) {
    return this.monthly.pipe(
      map((all): Series => ({
        sectionId,
        days: (all[sectionId] ?? []).map(([month, observations, sumDelayAdded]) => ({
          date: `${month}-01`,
          observations,
          sumDelayAdded,
        })),
      })),
    );
  }

  override card(from: string, to: string) {
    const file = `${encodeURIComponent(from)}_${encodeURIComponent(to)}`;
    return this.files.get<CardFile>(`demo/cards/${file}.json`).pipe(
      map((c): SectionCardData => ({
        sentence: c.sentence,
        daily: c.days.map(([day, trainRuns, minutesPerTrainRun]) => ({
          date: new Date(FIRST_DAY + day * 86_400_000).toISOString().slice(0, 10),
          trainRuns,
          minutesPerTrainRun,
        })),
      })),
    );
  }

  override concentration() {
    return this.files.get<Concentration>('demo/concentration.json');
  }

  override months() {
    return this.files.get<Months>('demo/months.json');
  }
}
