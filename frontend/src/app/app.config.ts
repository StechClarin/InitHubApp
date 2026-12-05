import { ApplicationConfig, provideZoneChangeDetection, isDevMode, inject, provideAppInitializer } from '@angular/core';
import { provideRouter } from '@angular/router';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideAnimations } from '@angular/platform-browser/animations';
import { provideStore, provideState } from '@ngrx/store';
import { provideStoreDevtools } from '@ngrx/store-devtools';
import { UserFeature } from './features/profilmanagement/store/user/user.store';
import { DynamicRouterService } from './core/routing/dynamic-router.service';
import { routes } from './app.routes';
import { graphqlProvider } from './core/providers/graphql.provider';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { graphqlNameInterceptor } from './core/interceptors/graphql-name.interceptor';
import { establishmentInterceptor } from './core/interceptors/establishment.interceptor';
import { payloadShieldInterceptor } from './core/interceptors/payload-shield.interceptor';
import { errorInterceptor } from './core/interceptors/error.interceptor';

export function initializeRoutes(dynamicRouter: DynamicRouterService) {
  return () => dynamicRouter.loadDynamicRoutes();
}

export const appConfig: ApplicationConfig = {
  providers: [
    provideZoneChangeDetection({ eventCoalescing: true }),
    provideRouter(routes),
    provideAnimations(), // Required for Toast animations

    // HTTP Client with Interceptors
    provideHttpClient(withInterceptors([
      authInterceptor,          // 1. Token
      establishmentInterceptor, // 2. Establishment Context
      graphqlNameInterceptor,   // 3. URL renaming (Dev only)
      payloadShieldInterceptor, // 4. Network Inspector Payload Shield (Prod)
      errorInterceptor          // 5. Global Error Handling
    ])),

    provideAppInitializer(() => inject(DynamicRouterService).loadDynamicRoutes()),

    // Apollo
    graphqlProvider,

    // NgRx (DevTools strictement désactivés en production pour masquer l'état dans l'inspecteur)
    provideStore(),
    provideState(UserFeature),
    ...(isDevMode() ? [provideStoreDevtools({ maxAge: 25 })] : [])
  ]
};