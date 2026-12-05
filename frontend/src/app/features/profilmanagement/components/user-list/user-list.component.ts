import { Component, OnInit, inject, OnDestroy, signal, computed, viewChild, TemplateRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormGroup, FormControl } from '@angular/forms';
import { Store } from '@ngrx/store';
import { Observable, Subject } from 'rxjs';
import { map, take, debounceTime, distinctUntilChanged, takeUntil } from 'rxjs/operators';

import { BaseModalListComponent } from '@core/abstracts/base-modal-list.component';
import { User } from '../../models/user.model';
import { UserActions, selectUserFilters } from '../../store/user/user.store';
import { UserFormComponent } from '../user-form/user-form.component';
import { UserDetailComponent } from '../user-detail/user-detail.component';
import { UserService } from '../../services/user.service';
import { RoleService } from '../../services/role.service';
import { UiModalComponent } from '@shared/components/ui-modal/ui-modal.component';
import { UiPaginationComponent } from '@shared/components/ui-pagination/ui-pagination.component';

import { UiDropdownComponent } from '@shared/components/ui-dropdown/ui-dropdown.component';
import { UiStatusBadgeComponent } from '@shared/components/ui-status-badge/ui-status-badge.component';
import { UiAvatarComponent } from '@shared/components/ui-avatar/ui-avatar.component';
import { UiListPageComponent } from '@shared/components/ui-list-page/ui-list-page.component';
import { UiExportModalComponent } from '@shared/components/ui-export-modal/ui-export-modal.component';
import { UiToolbarComponent } from '@shared/components/ui-toolbar/ui-toolbar.component';
import { UiFilterPanelComponent } from '@shared/components/ui-filter-panel/ui-filter-panel.component';
import { UiConfirmModalComponent } from '@shared/components/ui-confirm-modal/ui-confirm-modal.component';
import { UiTableComponent, UiTableColumn } from '@shared/components/ui-table/ui-table.component';
import { UiButtonComponent } from '@shared/components/ui-button/ui-button.component';
import { HasPermissionDirective } from '@core/guards/has-permission.directive';
import { PermissionService } from '@core/services/permission.service';

@Component({
  selector: 'app-user-list',
  imports: [CommonModule, ReactiveFormsModule, UserFormComponent, UiModalComponent, UiPaginationComponent, UiDropdownComponent, UiStatusBadgeComponent, UiAvatarComponent, UserDetailComponent, UiListPageComponent, UiExportModalComponent, UiToolbarComponent, UiFilterPanelComponent, UiConfirmModalComponent, UiTableComponent, UiButtonComponent, HasPermissionDirective],
  templateUrl: './user-list.component.html'
})
export class UserListComponent extends BaseModalListComponent<User> implements OnInit, OnDestroy {

  ngOnDestroy() {
    this.destroy$.next();
    this.destroy$.complete();
  }

  query = inject(UserService).getQuery(); // Dynamic Query
  responseKey = 'users';

  private store = inject(Store);

  // Contrôles de formulaire pour les filtres
  protected Math = Math;
  searchControl = new FormControl('');
  isFiltersOpen = signal(false);

  private destroy$ = new Subject<void>();

  public service = inject(UserService); // Public pour être accessible par le template si besoin
  public permissionService = inject(PermissionService);
  private roleService = inject(RoleService); // Injected here for use in ngOnInit

  roles$!: Observable<any[]>;

  // Signal View Queries (Angular 22)
  readonly userCell = viewChild<TemplateRef<any>>('userCell');
  readonly roleCell = viewChild<TemplateRef<any>>('roleCell');
  readonly statusCell = viewChild<TemplateRef<any>>('statusCell');
  readonly dateCell = viewChild<TemplateRef<any>>('dateCell');
  readonly actionsCell = viewChild<TemplateRef<any>>('actionsCell');

  readonly tableColumnsSignal = computed<UiTableColumn[]>(() => [
    { header: 'Utilisateur', template: this.userCell() },
    { header: 'Rôle', template: this.roleCell() },
    { header: 'Statut', template: this.statusCell() },
    { header: 'Date d\'inscription', template: this.dateCell() }
  ]);

  get tableColumns(): UiTableColumn[] {
    return this.tableColumnsSignal();
  }

  initFilterForm(): FormGroup {
    return this.fb.group({
      username: [''], // Mappé au searchControl via sync
      email: [''],
      role: [''],
      status_active: [false],
      status_inactive: [false]
    });
  }

  protected override getFilterVariables(): any {
    const values = { ...this.filterForm.value };

    // Map checkboxes to isActive boolean
    if (values.status_active && !values.status_inactive) {
      values.isActive = true;
    } else if (!values.status_active && values.status_inactive) {
      values.isActive = false;
    }

    delete values.status_active;
    delete values.status_inactive;

    return values;
  }

  override ngOnInit(): void {
    // 0. Initialiser le formulaire AVANT tout le reste
    this.filterForm = this.initFilterForm();

    // Initialize table columns
    // We need to do this in ngAfterViewInit normally to access ViewChilds, 
    // but since we pass templates to the child component, we can define the structure here 
    // and the templates will be resolved when passed to the input.
    // However, ViewChilds are only available after view init.
    // So we'll initialize columns in ngAfterViewInit.

    // Charger les rôles pour le filtre
    this.roles$ = this.apollo.watchQuery<any>({
      query: this.roleService.getQuery()
    }).valueChanges.pipe(
      map(result => result.data.roles)
    );

    // 1. Restauration des filtres depuis le Store (AVANT d'initialiser la query)
    console.log('[UserListComponent] Waiting for filters...');
    this.store.select(selectUserFilters).pipe(take(1)).subscribe(filters => {
      console.log('[UserListComponent] Filters received:', filters);
      if (filters && Object.keys(filters).length > 0) {
        console.log("⚡ Filtres restaurés:", filters);
        this.filterForm.patchValue(filters, { emitEvent: false });
      }

      // 2. Initialisation de la requête (QueryRef) une fois les filtres appliqués
      console.log('[UserListComponent] Initializing query...');
      this.initQuery();
    });

    // 4. Synchro Search Input -> Store
    this.searchControl.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntil(this.destroy$)
    ).subscribe((value: any) => {
      this.filterForm.patchValue({ username: value }, { emitEvent: false });
      this.dispatchFilters();
    });

    // 5. Synchro Filtres Avancés -> Store
    this.filterForm.valueChanges.pipe(
      debounceTime(300),
      distinctUntilChanged(),
      takeUntil(this.destroy$)
    ).subscribe(() => {
      this.dispatchFilters();
    });
  }

  dispatchFilters() {
    const filters = this.filterForm.value;
    this.store.dispatch(UserActions.setFilters({ filters }));
    this.currentPage.set(1); // Reset page on filter change
    this.refresh();
  }

  toggleFilters() {
    this.isFiltersOpen.update(v => !v);
  }

  resetFilters() {
    this.searchControl.setValue('');
    this.filterForm.reset();
  }

  override refresh() {
    this.store.dispatch(UserActions.setFilters({ filters: this.filterForm.value }));
    super.refresh();
  }

  // Configuration de l'export PDF
  protected override getExportConfig() {
    return {
      title: 'Liste des Utilisateurs',
      columns: [
        { header: 'Utilisateur', key: 'username' },
        { header: 'Email', key: 'email' },
        {
          header: 'Rôle',
          key: 'roles',
          format: (roles: any[]) => roles && roles.length > 0 ? roles.map(r => r.name).join(', ') : 'Aucun'
        },
        {
          header: 'Statut',
          key: 'isActive',
          format: (isActive: boolean) => isActive ? 'Actif' : 'Inactif'
        },
        {
          header: 'Date d\'inscription',
          key: 'dateJoined',
          format: (date: string) => new Date(date).toLocaleDateString('fr-FR')
        }
      ]
    };
  }
}