import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  ActionItem,
  BankEntity,
  Regulation,
  RegulationDetail,
} from './models';

/**
 * All requests target the relative `/api` path. In production the frontend
 * nginx container proxies `/api` to the backend service; during local dev the
 * Angular dev-server proxy (proxy.conf.json) forwards to localhost:8080.
 */
@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly base = '/api';

  constructor(private http: HttpClient) {}

  listRegulations(): Observable<{ regulations: Regulation[]; count: number }> {
    return this.http.get<{ regulations: Regulation[]; count: number }>(
      `${this.base}/regulations`,
    );
  }

  getRegulation(id: string): Observable<RegulationDetail> {
    return this.http.get<RegulationDetail>(`${this.base}/regulations/${id}`);
  }

  ingestText(payload: Partial<Regulation> & { text: string }): Observable<any> {
    return this.http.post(`${this.base}/regulations`, payload);
  }

  uploadFile(file: File, meta: Record<string, string>): Observable<any> {
    const form = new FormData();
    form.append('file', file);
    Object.entries(meta).forEach(([k, v]) => v && form.append(k, v));
    return this.http.post(`${this.base}/regulations`, form);
  }

  pullSources(maxPerFeed = 3): Observable<any> {
    return this.http.post(`${this.base}/ingest/pull`, { max_per_feed: maxPerFeed });
  }

  listActions(params: { regulation_id?: string; status?: string } = {}): Observable<{
    actions: ActionItem[];
    count: number;
  }> {
    const qs = new URLSearchParams(params as Record<string, string>).toString();
    return this.http.get<{ actions: ActionItem[]; count: number }>(
      `${this.base}/actions${qs ? '?' + qs : ''}`,
    );
  }

  updateAction(id: string, fields: Partial<ActionItem>): Observable<ActionItem> {
    return this.http.patch<ActionItem>(`${this.base}/actions/${id}`, fields);
  }

  listEntities(): Observable<{ entities: BankEntity[]; count: number }> {
    return this.http.get<{ entities: BankEntity[]; count: number }>(
      `${this.base}/entities`,
    );
  }
}
