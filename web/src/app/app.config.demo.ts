import { provideHttpClient } from '@angular/common/http';
import { ApplicationConfig, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideRouter, withHashLocation } from '@angular/router';
import { Api } from './api';
import { routes } from './app.routes.demo';
import { DemoApi } from './demo-api';

/** Takes the place of app.config.ts in the demo build. Hash URLs, so that a reload works on Pages. */
export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withHashLocation()),
    provideHttpClient(),
    { provide: Api, useClass: DemoApi },
  ],
};
