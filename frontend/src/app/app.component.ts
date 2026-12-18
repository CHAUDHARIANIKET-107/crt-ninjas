import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header class="topbar">
      <div class="brand">
        <span class="logo">◆</span>
        <div>
          <div class="title">RegIntel</div>
          <div class="subtitle">Regulatory Change Impact Analyzer</div>
        </div>
      </div>
      <nav>
        <a routerLink="/dashboard" routerLinkActive="active">Dashboard</a>
        <a routerLink="/upload" routerLinkActive="active">Ingest</a>
        <a routerLink="/workflow" routerLinkActive="active">Workflow</a>
      </nav>
    </header>
    <main class="content">
      <router-outlet></router-outlet>
    </main>
  `,
})
export class AppComponent {}
