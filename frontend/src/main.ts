import { isDevMode } from '@angular/core';
import { bootstrapApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { AppComponent } from './app/app.component';

// En production, on neutralise les sorties console pour ne rien exposer dans l'onglet Console ("Inspecter")
if (!isDevMode()) {
  const noop = (): void => {};
  console.log = noop;
  console.debug = noop;
  console.info = noop;
  console.warn = noop;
}

bootstrapApplication(AppComponent, appConfig)
  .catch((err) => {
    if (isDevMode()) {
      console.error(err);
    }
  });
