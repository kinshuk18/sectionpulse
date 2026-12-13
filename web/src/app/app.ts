import { Component, inject } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Auth } from './auth';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header>
      <strong>SectionPulse</strong>
      @if (auth.role()) {
        <nav>
          <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Bottlenecks</a>
          <a routerLink="/summary" routerLinkActive="active">Summary</a>
          <a routerLink="/train" routerLinkActive="active">Train forecast</a>
          <span class="note">{{ auth.role() }}</span>
          <button type="button" (click)="logout()">Sign out</button>
        </nav>
      }
    </header>
    <main><router-outlet /></main>
    <footer>
      Scraped third-party public data (etrain.info via Kaggle), February 2025 to February 2026.
      Not official CRIS, NTES or RTIS data. Not for operational use.
    </footer>
  `,
})
export class App {
  readonly auth = inject(Auth);
  private readonly router = inject(Router);

  logout(): void {
    this.auth.logout();
    this.router.navigate(['/login']);
  }
}
