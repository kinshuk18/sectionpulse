import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

/** "ATARIA JN" -> "Ataria Jn" */
export function titleCase(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join(' ');
}

/** "Full Name (CODE)", falling back to the name the data already carries, then to the bare code. */
export function stationLabel(names: Record<string, string>, code: string, fallback?: string | null): string {
  const full = names[code] ?? (fallback ? titleCase(fallback) : null);
  return full ? `${full} (${code})` : code;
}

/**
 * Full station names from station-names.json (scripts/export_station_names.py, built from
 * data/raw/station_full_names.csv). The same file serves the full app and the public demo.
 */
@Injectable({ providedIn: 'root' })
export class Stations {
  private readonly names = signal<Record<string, string>>({});

  constructor() {
    inject(HttpClient)
      .get<Record<string, string>>('station-names.json')
      .subscribe({ next: (n) => this.names.set(n), error: () => this.names.set({}) });
  }

  label(code: string, fallback?: string | null): string {
    return stationLabel(this.names(), code, fallback);
  }
}
