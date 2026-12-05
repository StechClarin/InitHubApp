# 🚀 Plan d'Attaque : Migration Frontend vers Angular 22 (`frontend22`)

> **Objectif** : Créer une copie conforme et industrielle de `frontend/` dans `frontend22/` tournant sous **Angular 22.2.5**, en deux phases :
> 1. **Phase 1 (Iso-Architecture 1:1)** : Respect strict de l'architecture actuelle (`Base*`, `DynamicRouterService`, UI Kit `shared/components/ui-*`, GraphQL Codegen, NgRx `createFilterStore`) avec compilation à **0 erreur**.
> 2. **Phase 2 (Conventions Angular 22)** : Modernisation progressive vers les standards Angular 22 (`@if`/`@for`/`@switch`, `viewChild()` + `computed()`, `provideAppInitializer()`, décorateurs `standalone` implicites) et refactorisations DRY identifiées.

---

## 🔍 0. Pré-requis & Matrice de Compatibilité

- [x] **Runtime Node.js** : Node `v22.23.4` installé via `nvm` (requis par Angular 22 : `^22.22.3 || ^24.15.0 || >=26.0.0`).
- [x] **Packages Cibles Angular 22** :
  - `@angular/core`, `@angular/cli`, `@angular/common`, `@angular/router`, `@angular/forms`, `@angular/animations`, `@angular/build`, `@angular/compiler-cli` : `^22.2.5`
  - `zone.js` : `~0.15.0`
  - `typescript` : `~6.0.0`
  - `@ngrx/store`, `@ngrx/store-devtools` : `^22.0.1`
  - `apollo-angular` : `^7.0.0` (`@apollo/client` `^3.13.1`, `graphql` `^16.8.1`)
  - `ng-apexcharts` : `^1.17.1` + `apexcharts` `^5.10.3`
  - `ngx-skeleton-loader` : `^14.0.0`
  - `tailwindcss` : `^3.4.17` (`postcss`, `autoprefixer`)
  - Exports : `xlsx` `^0.18.5`, `jspdf` `^3.0.4`, `jspdf-autotable` `^5.0.2`
  - Codegen : `@graphql-codegen/cli`, `@graphql-codegen/near-operation-file-preset`, `@graphql-codegen/typescript`, `@graphql-codegen/typescript-operations`, `@graphql-codegen/typescript-apollo-angular`

---

## 🏗️ PHASE 1 : Migration Exacte 1:1 (Architecture Actuelle Intacte)

### Étape 1.1 — Initialisation du Workspace `frontend22/`
- [x] Créer le dossier `/home/stechclarin/personnel/DesktopLauncherApp/project_init_django_Angular/InitHubApp/frontend22`.
- [x] Configurer `package.json` avec les versions compatibles Angular 22 et installer les dépendances (`npm install` sous Node 22 + `@oxc-parser/binding-linux-x64-gnu`).

### Étape 1.2 — Alignement des Configurations & Outillages
- [x] Copier et adapter `angular.json` :
  - Builder `@angular-devkit/build-angular:application` (`tsConfig: "tsconfig.app.json"`).
  - Assets : `public/` (icônes `f_*.svg`) et `src/assets`.
  - Styles : `src/styles.scss`.
  - `allowedCommonJsDependencies` : `["canvg", "html2canvas", "raf", "rgbcolor", "core-js", "jspdf", "jspdf-autotable", "xlsx"]`.
  - `proxyConfig` : `proxy.conf.json`.
- [x] Copier `tsconfig.json`, `tsconfig.app.json`, `tsconfig.spec.json` avec tous les alias de chemins TypeScript 6.0 (sans `baseUrl` déprécié) :
  - `@core/*` → `./src/app/core/*`
  - `@shared/*` → `./src/app/shared/*`
  - `@features/*` → `./src/app/features/*`
  - `@layout/*` → `./src/app/layout/*`
  - `@env/*` → `./src/environments/*`
  - `@app/*` → `./src/app/*`
- [x] Copier `tailwind.config.js`, `postcss.config.js`, `proxy.conf.json`, `codegen.ts`, `Dockerfile`, `nginx.conf`.

### Étape 1.3 — Clonage de l'Arborescence Applicative
- [x] Copier `public/` (icônes SVG) et `src/` (`index.html`, `main.ts`, `styles.scss`, `environments/`).
- [x] Copier `src/app/core/` :
  - `abstracts/` : `BaseService`, `BaseListComponent`, `BaseModalListComponent`, `BaseFormComponent`, `BaseModalFormComponent`.
  - `guards/` : `auth.guard.ts`, `has-permission.directive.ts`.
  - `interceptors/` : `auth.interceptor.ts`, `establishment.interceptor.ts`, `graphql-name.interceptor.ts`, `error.interceptor.ts`.
  - `providers/` : `graphql.provider.ts`.
  - `routing/` : `dynamic-router.service.ts`, `component.registry.ts`, `routes.enum.ts`.
  - `services/` : `auth.service.ts`, `logging.service.ts`, `module-state.service.ts`, `permission.service.ts`, `structure-state.service.ts`, `toast.service.ts`.
  - `store/` : `filter.factory.ts`.
  - `utils/` & `validators/` : `form.utils.ts`, `custom-validators.ts`.
- [x] Copier `src/app/shared/` (les 25 composants `ui-*` + `click-outside.directive.ts`).
- [x] Copier `src/app/layout/` (`header`, `sidebar`, `main-layout`).
- [x] Copier `src/app/features/` (`auth`, `dashboard`, `documents`, `map-tracking`, `profilmanagement`) et `src/app/graphql/types.ts`.

### Étape 1.4 — Corrections Chirurgicales de Compatibilité Angular 22
- [x] **`effect()` options** : Retirer `{ allowSignalWrites: true }` (déprécié/supprimé car actif par défaut depuis Angular 19+) dans `BaseListComponent` et `DashboardComponent`.
- [x] **ESM strict (`AuthService.logout`)** : Remplacer `require('./module-state.service')` par l'import ESM `ModuleStateService` avec `this.injector.get(ModuleStateService)`.
- [x] **`app.config.ts`** : Remplacer `APP_INITIALIZER` par `provideAppInitializer(() => inject(DynamicRouterService).loadDynamicRoutes())`.
- [x] **Validation Build (Zero-Error Policy)** : `npm run build` dans `frontend22/` passe avec **0 erreur et 0 warning**.

---

## ⚡ PHASE 2 : Application des Conventions Angular 22 & Refacto-First

### Étape 2.1 — Nouvelles Conventions Angular 22
- [x] **Control Flow Natif (`@if`, `@for`, `@switch`)** :
  - 100% des templates utilisent `@if`, `@for`, `@switch` et diagnostics `NG8107` nettoyés (`ui-input`, `ui-select`, `ui-multi-select`, `user-detail`).
- [x] **Signal APIs (`viewChild()` + `computed()`)** :
  - Migration des `@ViewChild` (`userCell`, `roleCell`, `statusCell`, `dateCell`, `permissionsCell`, `actionsCell`) dans `UserListComponent` et `RoleListComponent` vers `viewChild<TemplateRef<any>>()` + `computed<UiTableColumn[]>()`, éliminant `AfterViewInit`, `setTimeout` et `ChangeDetectorRef.detectChanges()`.
- [x] **Décorateurs `@Component` / `@Directive` épurés** :
  - Suppression de `standalone: true` explicite (implicite par défaut en Angular 22) sur tous les composants et directives.

### Étape 2.2 — Chantiers "Refacto-First" (DRY)
- [x] **Unification JWT / `isSuperAdmin()`** :
  - Création de `src/app/core/utils/jwt.utils.ts` (`JwtUtils`) utilisé à la fois par `AuthService` et `PermissionService` (zéro duplication et zéro dépendance circulaire).
- [x] **Factorisation Import/Export dans `BaseListComponent`** :
  - Remontée de `handleFileOperation()`, `onImport()`, `onDownloadTemplate()` et `downloadFile(blob)` de `UserListComponent` vers `BaseListComponent` pour que toutes les listes héritent gratuitement de l'import CSV/Excel et du téléchargement de trame.
- [x] **Zéro Route Hardcodée** :
  - Ajout de `SystemRoutes` (`LOGIN = '/login'`, `DASHBOARD = '/dashboard'`) dans `routes.enum.ts` (et dans `start_generate_routes.py`) et remplacement dans `Layout` (`MainLayoutComponent`, `SidebarComponent`), `AuthService`, `ErrorInterceptor` et `MapTrackingComponent`.
- [x] **Outillage `./snake` & `start_generate_routes.py`** :
  - `snake updategql` et `start_generate_routes.py` supportent automatiquement `frontend` et `frontend22`.

---

## ✅ Definition of Done (DoD)
- [x] `frontend/` original intact (aucune régression).
- [x] `frontend22/` compile à 100% sous Angular 22 (`npm run build` → 0 erreur, 0 warning).
- [x] `./snake check` passe sans aucune erreur côté Backend.
- [x] Toutes les règles d'architecture (`BaseService`, `BaseListComponent`, `BaseModalListComponent`, `BaseFormComponent`, `DynamicRouterService`, UI Kit `shared/components/ui-*`) sont respectées.
