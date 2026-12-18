import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { ApiService } from '../../api.service';
import { ActionItem } from '../../models';

@Component({
  selector: 'app-workflow',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './workflow.component.html',
  styleUrl: './workflow.component.scss',
})
export class WorkflowComponent implements OnInit {
  actions: ActionItem[] = [];
  loading = true;
  statusFilter = '';
  savingId = '';

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading = true;
    this.api
      .listActions(this.statusFilter ? { status: this.statusFilter } : {})
      .subscribe({
        next: (res) => {
          this.actions = res.actions;
          this.loading = false;
        },
        error: () => (this.loading = false),
      });
  }

  save(action: ActionItem, fields: Partial<ActionItem>): void {
    this.savingId = action.id;
    this.api.updateAction(action.id, fields).subscribe({
      next: () => (this.savingId = ''),
      error: () => (this.savingId = ''),
    });
  }
}
