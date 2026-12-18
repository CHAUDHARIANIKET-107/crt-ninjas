import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { ApiService } from '../../api.service';
import { ImpactEdge, RegulationDetail, Section } from '../../models';

@Component({
  selector: 'app-regulation-detail',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './regulation-detail.component.html',
  styleUrl: './regulation-detail.component.scss',
})
export class RegulationDetailComponent implements OnInit {
  data: RegulationDetail | null = null;
  loading = true;

  constructor(private api: ApiService, private route: ActivatedRoute) {}

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id')!;
    this.api.getRegulation(id).subscribe({
      next: (res) => {
        res.impact_edges.sort((a: ImpactEdge, b: ImpactEdge) => b.impact_score - a.impact_score);
        res.sections.sort((a: Section, b: Section) => a.order - b.order);
        this.data = res;
        this.loading = false;
      },
      error: () => (this.loading = false),
    });
  }
}
