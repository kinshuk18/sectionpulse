import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { Auth } from './auth';

@Component({
  selector: 'app-login',
  imports: [FormsModule],
  template: `
    <form class="card login" (ngSubmit)="submit()">
      <h2>Sign in</h2>
      <label>Username <input name="username" [(ngModel)]="username" required autocomplete="username" /></label>
      <label>Password
        <input name="password" type="password" [(ngModel)]="password" required autocomplete="current-password" />
      </label>
      <button type="submit" [disabled]="busy()">Sign in</button>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
    </form>
  `,
})
export class Login {
  private readonly auth = inject(Auth);
  private readonly router = inject(Router);
  username = '';
  password = '';
  readonly busy = signal(false);
  readonly error = signal('');

  submit(): void {
    this.busy.set(true);
    this.error.set('');
    this.auth.login(this.username, this.password).subscribe({
      next: () => this.router.navigate(['/']),
      error: (e) => {
        this.busy.set(false);
        this.error.set(e.status === 401 || e.status === 400 ? 'Wrong username or password.' : 'API not reachable.');
      },
    });
  }
}
