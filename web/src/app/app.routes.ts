import { Routes } from '@angular/router';
import { signedIn } from './auth';

export const routes: Routes = [
  { path: 'login', loadComponent: () => import('./login').then((m) => m.Login) },
  { path: '', canActivate: [signedIn], loadComponent: () => import('./home').then((m) => m.Home) },
  { path: 'map', canActivate: [signedIn], loadComponent: () => import('./dashboard').then((m) => m.Dashboard) },
  { path: 'summary', canActivate: [signedIn], loadComponent: () => import('./summary').then((m) => m.Summary) },
  { path: 'train', canActivate: [signedIn], loadComponent: () => import('./train-lookup').then((m) => m.TrainLookup) },
  { path: '**', redirectTo: '' },
];
