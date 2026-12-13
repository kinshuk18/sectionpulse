import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

interface TestFigures {
  n: number;
  mae_model_p50: number;
  mae_carry_forward: number;
  mae_historical_median: number;
  p90_coverage_model_calibrated: number;
}

/** headline.json, written from reports/*.json by scripts/export_headline.py. */
export interface HeadlineFigures {
  recordsAnalysed: number;
  recordsIn: number;
  stretchesRanked: number;
  credibleStretches: number;
  flaggedStretches: number;
  testPeriod: string;
  test: TestFigures;
  testClean: TestFigures;
}

@Injectable({ providedIn: 'root' })
export class Headline {
  readonly figures = signal<HeadlineFigures | null>(null);

  constructor() {
    // relative path, so it follows the base href of the demo site
    inject(HttpClient)
      .get<HeadlineFigures>('headline.json')
      .subscribe({ next: (h) => this.figures.set(h), error: () => this.figures.set(null) });
  }
}
