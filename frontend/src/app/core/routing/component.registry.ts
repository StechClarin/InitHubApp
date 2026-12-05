import { AppRoutes } from './routes.enum';

export const COMPONENT_REGISTRY: Record<string, () => Promise<any>> = {
  [AppRoutes.COMPTES_UTILISATEURS]: () =>
    import('@features/profilmanagement/components/user-list/user-list.component').then(
      (m) => m.UserListComponent
    ),
  [AppRoutes.ROLES_AND_PERMISSIONS]: () =>
    import('@features/profilmanagement/components/role-list/role-list.component').then(
      (m) => m.RoleListComponent
    ),
  [AppRoutes.ETABLISSEMENTS]: () =>
    import('@features/profilmanagement/components/establishment-list/establishment-list.component').then(
      (m) => m.EstablishmentListComponent
    )
};
