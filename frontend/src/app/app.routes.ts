import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
  {
    path: 'dashboard',
    loadComponent: () =>
      import('./pages/dashboard/dashboard.component').then((m) => m.DashboardComponent),
  },
  {
    path: 'upload',
    loadComponent: () =>
      import('./pages/upload/upload.component').then((m) => m.UploadComponent),
  },
  {
    path: 'workflow',
    loadComponent: () =>
      import('./pages/workflow/workflow.component').then((m) => m.WorkflowComponent),
  },
  {
    path: 'regulations/:id',
    loadComponent: () =>
      import('./pages/regulation-detail/regulation-detail.component').then(
        (m) => m.RegulationDetailComponent,
      ),
  },
  { path: '**', redirectTo: 'dashboard' },
];
