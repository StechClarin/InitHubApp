import { Component, inject, Input, OnChanges, SimpleChanges } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ReactiveFormsModule, Validators, FormGroup } from '@angular/forms';
import { Observable } from 'rxjs';
import { tap } from 'rxjs/operators';

import { UiInputComponent } from '@shared/components/ui-input/ui-input.component';
import { UiFormComponent } from '@shared/components/ui-form/ui-form.component';
import { UiMediaInputComponent } from '@shared/components/ui-media-input/ui-media-input.component';
import { BaseModalFormComponent } from '@core/abstracts/base-modal-form.component';
import { StructureStateService } from '@core/services/structure-state.service';
import { EstablishmentService } from '../../services/establishment.service';

@Component({
  selector: 'app-establishment-form',
  imports: [CommonModule, ReactiveFormsModule, UiInputComponent, UiFormComponent, UiMediaInputComponent],
  template: `
    <app-ui-form
      [formErrors]="formErrors"
      [title]="establishment ? 'Modifier l\\'Établissement' : 'Nouvel Établissement'"
      [formGroup]="form"
      [isLoading]="isSubmitting"
      [errorMessage]="errorMessage"
      [submitLabel]="establishment ? 'Modifier' : 'Créer'"
      (submitForm)="onSubmit()"
      (cancel)="onCancel()">

      <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div class="col-span-1 md:col-span-2 flex justify-center mb-2">
          <app-ui-media-input
            formControlName="logo"
            shape="circle"
            size="md"
            label="Logo de l'établissement"
          ></app-ui-media-input>
        </div>

        <app-ui-input
          label="Nom de l'établissement"
          [control]="getControl('name')"
          [required]="true"
          placeholder="ex: Direction Générale"
        ></app-ui-input>

        <app-ui-input
          label="Code / Identifiant"
          [control]="getControl('code')"
          placeholder="ex: ETS-001"
        ></app-ui-input>

        <app-ui-input
          label="Ville"
          [control]="getControl('city')"
          placeholder="ex: Douala"
        ></app-ui-input>

        <app-ui-input
          label="Pays"
          [control]="getControl('country')"
          placeholder="ex: Cameroun"
        ></app-ui-input>

        <app-ui-input
          label="Téléphone"
          [control]="getControl('phone')"
          placeholder="ex: +237 600 00 00 00"
        ></app-ui-input>

        <app-ui-input
          label="Email"
          type="email"
          [control]="getControl('email')"
          placeholder="contact@entreprise.com"
        ></app-ui-input>

        <app-ui-input
          label="NIF / Matricule fiscal"
          [control]="getControl('tax_id')"
          placeholder="Numéro d'identification fiscale"
        ></app-ui-input>

        <app-ui-input
          label="Site web"
          [control]="getControl('website')"
          placeholder="https://..."
        ></app-ui-input>

        <div class="col-span-1 md:col-span-2">
          <app-ui-input
            label="Slogan / Devise"
            [control]="getControl('slogan')"
            placeholder="Devise ou slogan de l'entité"
          ></app-ui-input>
        </div>

        <div class="col-span-1 md:col-span-2">
          <app-ui-input
            label="Adresse physique"
            [control]="getControl('address')"
            placeholder="Rue, quartier, boîte postale..."
          ></app-ui-input>
        </div>
      </div>
    </app-ui-form>
  `
})
export class EstablishmentFormComponent extends BaseModalFormComponent implements OnChanges {
  private establishmentService = inject(EstablishmentService);
  private structureState = inject(StructureStateService);

  @Input() establishment: any | null = null;

  override form!: FormGroup;

  initForm(): FormGroup {
    return this.fb.group({
      logo: [null],
      name: ['', [Validators.required, Validators.minLength(2)]],
      code: [''],
      city: [''],
      country: ['Cameroun'],
      phone: [''],
      email: ['', [Validators.email]],
      tax_id: [''],
      website: [''],
      slogan: [''],
      address: ['']
    });
  }

  ngOnChanges(changes: SimpleChanges) {
    if (!this.form) return;
    if (changes['establishment']) {
      if (this.establishment) {
        this.form.patchValue({
          logo: this.getPhotoUrl(this.establishment.logo) as any,
          name: this.establishment.name || '',
          code: this.establishment.code || '',
          city: this.establishment.city || '',
          country: this.establishment.country || 'Cameroun',
          phone: this.establishment.phone || '',
          email: this.establishment.email || '',
          tax_id: this.establishment.taxId || this.establishment.tax_id || '',
          website: this.establishment.website || '',
          slogan: this.establishment.slogan || '',
          address: this.establishment.address || ''
        });
      } else {
        this.form.reset({ country: 'Cameroun' });
      }
    }
  }

  onSubmit() {
    super.submit();
  }

  save(): Observable<any> {
    const formData = new FormData();
    const val = this.form.value;

    const textFields = ['name', 'code', 'city', 'country', 'phone', 'email', 'tax_id', 'website', 'slogan', 'address'];
    for (const field of textFields) {
      if (val[field] !== null && val[field] !== undefined && val[field] !== '') {
        formData.append(field, val[field]);
      }
    }

    if (this.establishment?.id) {
      formData.append('id', String(this.establishment.id));
    }

    const logo = this.form.get('logo')?.value as any;
    if (logo instanceof File) {
      formData.append('logo', logo);
    }

    return this.establishmentService.save(formData).pipe(
      tap(() => this.structureState.fetchEstablishments())
    );
  }
}

