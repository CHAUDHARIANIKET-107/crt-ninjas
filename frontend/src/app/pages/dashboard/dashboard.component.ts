import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';

import { ApiService } from '../../api.service';
import { Regulation } from '../../models';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  regulations: Regulation[] = [];
  loading = true;
  pulling = false;
  totalEntities = 0;

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.load();
    this.loadEntityCount();
  }

  loadEntityCount(): void {
    this.api.listEntities().subscribe({
      next: (res) => (this.totalEntities = res.count),
      error: () => (this.totalEntities = 0),
    });
  }

  /** Percentage of the bank's tracked entities matched (impacted) by a regulation. */
  matchPercent(r: Regulation): number {
    if (!this.totalEntities || !r.impact_summary) {
      return 0;
    }
    return Math.round(
      (r.impact_summary.impacted_entity_count / this.totalEntities) * 100,
    );
  }

  get total(): number {
    return this.regulations.length;
  }

  get highCount(): number {
    return this.regulations.filter(
      (r) => r.impact_summary?.overall_impact_level === 'High',
    ).length;
  }

  get mediumCount(): number {
    return this.regulations.filter(
      (r) => r.impact_summary?.overall_impact_level === 'Medium',
    ).length;
  }

  get impactedEntities(): number {
    return this.regulations.reduce(
      (sum, r) => sum + (r.impact_summary?.impacted_entity_count || 0),
      0,
    );
  }

  load(): void {
    this.loading = true;
    this.api.listRegulations().subscribe({
      next: (res) => {
        this.regulations = res.regulations;
        this.loading = false;
      },
      error: () => (this.loading = false),
    });
  }

  pull(): void {
    this.pulling = true;
    this.api.pullSources().subscribe({
      next: () => {
        this.pulling = false;
        this.load();
      },
      error: () => (this.pulling = false),
    });
  }
}
