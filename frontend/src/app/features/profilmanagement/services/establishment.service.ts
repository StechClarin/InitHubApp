import { Injectable, inject } from '@angular/core';
import { BaseService } from '@core/abstracts/base.service';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { GetAllEstablishmentsGQL, GetEstablishmentByIdGQL } from '../graphql/profil.generated';

@Injectable({
  providedIn: 'root'
})
export class EstablishmentService extends BaseService {
  override endpoint = 'establishment';

  private getAllEstablishmentsGQL = inject(GetAllEstablishmentsGQL);
  private getEstablishmentByIdGQL = inject(GetEstablishmentByIdGQL);

  getQuery() {
    return this.getAllEstablishmentsGQL.document;
  }

  override get_by_id(id: number | string): Observable<any> {
    return this.getEstablishmentByIdGQL.fetch({ id: String(id) }).pipe(
      map((result) => JSON.parse(JSON.stringify(result.data.establishment)))
    );
  }
}

