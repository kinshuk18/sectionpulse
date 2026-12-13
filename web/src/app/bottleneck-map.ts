import { Component, ElementRef, OnDestroy, afterNextRender, effect, inject, input, output, signal, viewChild } from '@angular/core';
import * as L from 'leaflet';
import { Bottleneck } from './api';
import { Stations } from './stations';

/** Colour bands for the average minutes a train lost on a stretch. The legend is drawn from this list. */
export const LOSS_BANDS = [
  { from: 20, label: '20 min or more', colour: '#7f0000' },
  { from: 12, label: '12 to 20 min', colour: '#d73027' },
  { from: 8, label: '8 to 12 min', colour: '#f46d43' },
  { from: -Infinity, label: 'under 8 min', colour: '#fdae61' },
];

export function lossColour(minutesPerTrain: number): string {
  return LOSS_BANDS.find((b) => minutesPerTrain >= b.from)!.colour;
}

export function drawable(s: Bottleneck): boolean {
  return s.fromLat != null && s.fromLon != null && s.toLat != null && s.toLon != null;
}

/** The railway network of mainland India (Kanyakumari to Baramulla, Gujarat to Assam), so the first view is India only. */
const INDIA: L.LatLngBoundsExpression = [
  [8, 68.5],
  [34.5, 96],
];

/** Panning stops a little outside India. */
const PAN_LIMIT: L.LatLngBoundsExpression = [
  [5, 64],
  [38, 100],
];

@Component({
  selector: 'app-bottleneck-map',
  template: `<div #host class="map" role="region" aria-label="Map of stretches between stations"></div>`,
})
export class BottleneckMap implements OnDestroy {
  readonly sections = input.required<Bottleneck[]>();
  readonly selected = input<number | null>(null);
  readonly picked = output<Bottleneck>();

  private readonly stations = inject(Stations);
  private readonly host = viewChild.required<ElementRef<HTMLDivElement>>('host');
  private readonly ready = signal(false);
  private map?: L.Map;
  private layer = L.layerGroup();

  constructor() {
    afterNextRender(() => {
      this.map = L.map(this.host().nativeElement, {
        minZoom: 4,
        maxBounds: PAN_LIMIT,
        maxBoundsViscosity: 1,
        // canvas with a wide click margin, so that thin lines are still easy to click or tap
        renderer: L.canvas({ tolerance: 8 }),
      });
      // the whole of India on load (whole zoom levels only: fractional ones leave seams between tiles)
      this.map.fitBounds(INDIA);
      // Esri World Light Gray: English labels, free to use with attribution, no key. (CARTO tiles now
      // answer "API key required".) The labels are a separate layer drawn on top of the plain base.
      const esri = 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/';
      L.tileLayer(esri + 'World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
        maxZoom: 16,
        attribution: 'Basemap &copy; Esri &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors',
      }).addTo(this.map);
      L.tileLayer(esri + 'World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}', { maxZoom: 16 }).addTo(this.map);
      this.layer.addTo(this.map);
      this.ready.set(true);
    });
    effect(() => {
      if (this.ready()) this.draw(this.sections(), this.selected());
    });
  }

  private draw(sections: Bottleneck[], selected: number | null): void {
    this.layer.clearLayers();
    let chosenLine: L.Polyline | undefined;
    for (const s of sections.filter(drawable)) {
      const ends: L.LatLngTuple[] = [
        [s.fromLat!, s.fromLon!],
        [s.toLat!, s.toLon!],
      ];
      const chosen = s.sectionId === selected;
      const line = L.polyline(ends, {
        color: chosen ? '#000' : lossColour(s.meanDelayAdded),
        weight: chosen ? 5 : 2.5,
        opacity: 0.9,
      });
      const label =
        `${this.stations.label(s.fromCode, s.fromName)} → ${this.stations.label(s.toCode, s.toName)}: ` +
        `${s.meanDelayAdded.toFixed(1)} min lost per train on average. Click for details.`;
      line.bindTooltip(label, { sticky: true }).on('click', () => this.picked.emit(s)).addTo(this.layer);
      if (chosen) chosenLine = line;
    }
    chosenLine?.bringToFront();
  }

  ngOnDestroy(): void {
    this.map?.remove();
  }
}
