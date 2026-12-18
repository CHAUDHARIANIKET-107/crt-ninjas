import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { ApiService } from '../../api.service';

@Component({
  selector: 'app-upload',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './upload.component.html',
  styleUrl: './upload.component.scss',
})
export class UploadComponent {
  fileTitle = '';
  fileJurisdiction = '';
  fileBody = '';
  selectedFile: File | null = null;

  textTitle = '';
  text = '';

  busy = false;
  message = '';
  error = false;

  constructor(private api: ApiService, private router: Router) {}

  onFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  upload(): void {
    if (!this.selectedFile) return;
    this.busy = true;
    this.message = '';
    this.api
      .uploadFile(this.selectedFile, {
        title: this.fileTitle,
        jurisdiction: this.fileJurisdiction,
        issuing_body: this.fileBody,
      })
      .subscribe({
        next: (res) => this.onDone(res),
        error: (err) => this.onError(err),
      });
  }

  submitText(): void {
    this.busy = true;
    this.message = '';
    this.api
      .ingestText({ text: this.text, title: this.textTitle })
      .subscribe({
        next: (res) => this.onDone(res),
        error: (err) => this.onError(err),
      });
  }

  private onDone(res: any): void {
    this.busy = false;
    this.error = false;
    if (res?.regulation_id) {
      this.router.navigate(['/regulations', res.regulation_id]);
    } else {
      this.message = 'Ingested.';
    }
  }

  private onError(err: any): void {
    this.busy = false;
    this.error = true;
    this.message = err?.error?.detail || err?.error?.error || 'Ingestion failed.';
  }
}
