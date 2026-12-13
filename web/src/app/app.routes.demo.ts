import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', loadComponent: () => import('./home').then((m) => m.Home) },
  { path: 'map', loadComponent: () => import('./dashboard').then((m) => m.Dashboard) },
  { path: 'summary', loadComponent: () => import('./summary').then((m) => m.Summary) },
  { path: 'train', loadComponent: () => import('./demo-runs').then((m) => m.DemoRuns) },
  { path: '**', redirectTo: '' },
];
