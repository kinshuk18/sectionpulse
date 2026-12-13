import { Component, inject } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Auth } from './auth';
import { DEMO } from './mode';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  host: { '[class.demo]': 'demo' },
  template: `
    @if (demo) {
      <div class="demo-banner" role="note">
        Public demo: read-only snapshot. Data scraped from etrain.info, not official NTES/RTIS data.
        Patterns, not causes.
      </div>
    }
    <header>
      <strong>SectionPulse</strong>
      <span class="tagline">Where trains lose time, and how late they may be</span>
      @if (demo || auth.role()) {
        <nav>
          <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Home</a>
          <a routerLink="/map" routerLinkActive="active">Map</a>
          <a routerLink="/summary" routerLinkActive="active">Summary</a>
          <a routerLink="/train" routerLinkActive="active">Train forecast</a>
          @if (!demo) {
            <span class="note">{{ auth.role() }}</span>
            <button type="button" (click)="logout()">Sign out</button>
          }
        </nav>
      }
    </header>
    <main><router-outlet /></main>
    <footer>
      Scraped third-party public data (etrain.info via Kaggle), February 2025 to February 2026.
      Not official NTES or RTIS data. Not for operational use.
    </footer>
  `,
})
export class App {
  readonly auth = inject(Auth);
  readonly demo = DEMO;
  private readonly router = inject(Router);

  logout(): void {
    this.auth.logout();
    this.router.navigate(['/login']);
  }
}
