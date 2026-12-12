import { Component, ElementRef, OnDestroy, afterNextRender, effect, input, output, signal, viewChild } from '@angular/core';
import * as L from 'leaflet';
import { Bottleneck } from './api';

export function persistenceColour(p: number): string {
  if (p >= 0.9) return '#b30000';
  if (p >= 0.75) return '#e34a33';
  if (p >= 0.5) return '#fc8d59';
  return '#4575b4';
}

export function drawable(s: Bottleneck): boolean {
  return s.fromLat != null && s.fromLon != null && s.toLat != null && s.toLon != null;
}

@Component({
  selector: 'app-bottleneck-map',
  template: `<div #host class="map" aria-label="Map of ranked sections"></div>`,
})
export class BottleneckMap implements OnDestroy {
  readonly sections = input.required<Bottleneck[]>();
  readonly selected = input<number | null>(null);
  readonly picked = output<Bottleneck>();

  private readonly host = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly ready = signal(false);
  private map?: L.Map;
  private layer = L.layerGroup();
  private fitted?: Bottleneck[];

  constructor() {
    afterNextRender(() => {
      this.map = L.map(this.host().nativeElement).setView([22.5, 80], 5);
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 18,
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(this.map);
      this.layer.addTo(this.map);
      this.ready.set(true);
    });
    effect(() => {
      if (this.ready()) this.draw(this.sections(), this.selected());
    });
  }

  private draw(sections: Bottleneck[], selected: number | null): void {
    this.layer.clearLayers();
    const bounds: L.LatLngTuple[] = [];
    for (const s of sections.filter(drawable)) {
      const ends: L.LatLngTuple[] = [
        [s.fromLat!, s.fromLon!],
        [s.toLat!, s.toLon!],
      ];
      bounds.push(...ends);
      const chosen = s.sectionId === selected;
      const style = { color: chosen ? '#000' : persistenceColour(s.persistence), weight: chosen ? 8 : 5 };
      const label = `${s.fromCode} → ${s.toCode}: adds delay on ${Math.round(s.persistence * 100)}% of ${s.days} days`;
      L.polyline(ends, style).bindTooltip(label).on('click', () => this.picked.emit(s)).addTo(this.layer);
      L.circleMarker(ends[1], { ...style, radius: 4 }).addTo(this.layer);
    }
    // move the view when the result set changes, not on every selection
    if (bounds.length && this.fitted !== sections) {
      this.map!.fitBounds(bounds, { padding: [20, 20] });
      this.fitted = sections;
    }
  }

  ngOnDestroy(): void {
    this.map?.remove();
  }
}
