import { Component, OnInit, inject, computed, viewChild, TemplateRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, FormGroup, FormControl } from '@angular/forms';
import { BaseModalListComponent } from '@core/abstracts/base-modal-list.component';
import { EstablishmentService } from '../../services/establishment.service';
import { EstablishmentFormComponent } from '../establishment-form/establishment-form.component';
import { UiListPageComponent } from '@shared/components/ui-list-page/ui-list-page.component';
import { UiExportModalComponent } from '@shared/components/ui-export-modal/ui-export-modal.component';
import { UiToolbarComponent } from '@shared/components/ui-toolbar/ui-toolbar.component';
import { UiConfirmModalComponent } from '@shared/components/ui-confirm-modal/ui-confirm-modal.component';
import { UiTableComponent, UiTableColumn } from '@shared/components/ui-table/ui-table.component';
import { UiButtonComponent } from '@shared/components/ui-button/ui-button.component';
import { UiPaginationComponent } from '@shared/components/ui-pagination/ui-pagination.component';
import { UiDropdownComponent } from '@shared/components/ui-dropdown/ui-dropdown.component';
import { UiModalComponent } from '@shared/components/ui-modal/ui-modal.component';
import { HasPermissionDirective } from '@core/guards/has-permission.directive';
import { PermissionService } from '@core/services/permission.service';
import { StructureStateService } from '@core/services/structure-state.service';

@Component({
  selector: 'app-establishment-list',
  imports: [
    CommonModule,
    ReactiveFormsModule,
    UiPaginationComponent,
    UiDropdownComponent,
    UiModalComponent,
    EstablishmentFormComponent,
    UiListPageComponent,
    UiExportModalComponent,
    UiToolbarComponent,
    UiConfirmModalComponent,
    UiTableComponent,
    UiButtonComponent,
    HasPermissionDirective
  ],
  templateUrl: './establishment-list.component.html'
})
export class EstablishmentListComponent extends BaseModalListComponent<any> implements OnInit {
  query = inject(EstablishmentService).getQuery();
  responseKey = 'establishments';

  public service = inject(EstablishmentService);
  public permissionService = inject(PermissionService);

  searchControl = new FormControl('');

  readonly statusCell = viewChild<TemplateRef<any>>('statusCell');
  readonly actionsCell = viewChild<TemplateRef<any>>('actionsCell');

  readonly tableColumnsSignal = computed<UiTableColumn[]>(() => [
    { header: 'Établissement', key: 'name', className: 'font-semibold text-gray-900' },
    { header: 'Ville', key: 'city' },
    { header: 'Téléphone', key: 'phone' },
    { header: 'Email', key: 'email' },
    { header: 'Statut', template: this.statusCell() }
  ]);

  get tableColumns(): UiTableColumn[] {
    return this.tableColumnsSignal();
  }

  override ngOnInit(): void {
    super.ngOnInit();

    this.searchControl.valueChanges.subscribe((val) => {
      this.filterForm.patchValue({ search: val });
      this.refresh();
    });
  }

  initFilterForm(): FormGroup {
    return this.fb.group({
      search: ['']
    });
  }

  override confirmDelete() {
    super.confirmDelete();
    setTimeout(() => this.structureState.fetchEstablishments(), 300);
  }

  protected override getExportConfig() {
    return {
      title: 'Liste des Établissements',
      columns: [
        { header: 'Nom', key: 'name' },
        { header: 'Ville', key: 'city' },
        { header: 'Pays', key: 'country' },
        { header: 'Téléphone', key: 'phone' },
        { header: 'Email', key: 'email' },
        { header: 'Adresse', key: 'address' }
      ]
    };
  }
}
