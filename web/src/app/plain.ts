import { Injectable, signal } from '@angular/core';
import { Bottleneck } from './api';

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
  'November', 'December'];

/** "2025-02" -> "Feb 2025". */
export function shortMonth(yyyyMm: string): string {
  const [y, m] = yyyyMm.split('-').map(Number);
  return `${MONTHS[m - 1].slice(0, 3)} ${y}`;
}

/** Text from the data, in the page's words: "stretch" not "section", months as "Feb 2025". */
export function plainText(text: string): string {
  return text
    .replace(/\b(S|s)ections\b/g, (_, s) => (s === 'S' ? 'Stretches' : 'stretches'))
    .replace(/\b(S|s)ection\b/g, (_, s) => (s === 'S' ? 'Stretch' : 'stretch'))
    .replace(new RegExp(`\\b(${MONTHS.join('|')}) (\\d{4})\\b`, 'g'), (_, m: string, y) => `${m.slice(0, 3)} ${y}`);
}

/** Minutes late as words: a negative figure is "N min early". */
export function late(minutes: number): string {
  const n = Math.round(minutes);
  return n < 0 ? `${-n} min early` : `${n} min`;
}

export type SortKey = 'total' | 'perTrain' | 'share';

export const SORT_OPTIONS: { key: SortKey; label: string }[] = [
  { key: 'total', label: 'Total hours lost' },
  { key: 'perTrain', label: 'Minutes lost per train' },
  { key: 'share', label: 'Share of days with delay' },
];

/** Hours lost over the whole period: minutes per train times train runs. */
export function totalHours(s: Bottleneck): number {
  return (s.meanDelayAdded * s.observations) / 60;
}

const VALUE: Record<SortKey, (s: Bottleneck) => number> = {
  total: totalHours,
  perTrain: (s) => s.meanDelayAdded,
  share: (s) => s.persistence,
};

/** The one ranking used by both Map and Summary: largest first, ties by stretch codes. */
export function rank(rows: Bottleneck[], key: SortKey): Bottleneck[] {
  const v = VALUE[key];
  return [...rows].sort(
    (a, b) => v(b) - v(a) || a.fromCode.localeCompare(b.fromCode) || a.toCode.localeCompare(b.toCode),
  );
}

/** Holds the chosen order, so Map and Summary always show the same ranking. */
@Injectable({ providedIn: 'root' })
export class Ranking {
  readonly sortBy = signal<SortKey>('total');
}
