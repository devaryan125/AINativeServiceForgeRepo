import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { Injectable } from '@angular/core';
import { forkJoin, map, Observable, of, switchMap, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import { Job } from '../models/job.model';
import { ReservationRequest, ReservationResponse, StockSummary } from '../models/reservation.model';
import { TechnicianService } from './technician.service';

@Injectable({ providedIn: 'root' })
export class PartsReservationService {
  private readonly baseUrl = environment.apiBaseUrl;
  private lastSubmission: { key: string; request: ReservationRequest } | null = null;

  constructor(private http: HttpClient, private technicians: TechnicianService) {}

  scheduledJobs(): Observable<Job[]> {
    return this.technicians.getTechnicians().pipe(
      switchMap(technicians => technicians.length
        ? forkJoin(technicians.map(technician => this.technicians.getJobsForTechnician(technician.id)))
        : of([] as Job[][])),
      map(groups => groups.flat().filter(job => job.status === 'SCHEDULED'))
    );
  }

  allStock(): Observable<StockSummary[]> {
    return this.http.get<StockSummary[]>(`${this.baseUrl}/parts`);
  }

  lowStock(): Observable<StockSummary[]> {
    return this.http.get<StockSummary[]>(`${this.baseUrl}/parts/low-stock`);
  }

  criticalLowStock(): Observable<StockSummary[]> {
    return this.http.get<StockSummary[]>(`${this.baseUrl}/parts/critical-low-stock`);
  }

  reserve(partId: number | null, jobId: number | null, quantity: number | null): Observable<ReservationResponse> {
    if (partId === null || jobId === null || quantity === null
        || !Number.isSafeInteger(partId) || partId <= 0
        || !Number.isSafeInteger(jobId) || jobId <= 0
        || !Number.isSafeInteger(quantity) || quantity <= 0 || quantity > 2147483647) {
      return throwError(() => new Error('Choose a job and enter a valid part ID and positive whole quantity.'));
    }
    if (!globalThis.crypto?.randomUUID) {
      return throwError(() => new Error('A secure idempotency key cannot be generated in this browser.'));
    }
    this.lastSubmission = { key: globalThis.crypto.randomUUID(), request: { partId, jobId, quantity } };
    return this.send(this.lastSubmission);
  }

  get canRetry(): boolean {
    return this.lastSubmission !== null;
  }

  retry(): Observable<ReservationResponse> {
    if (this.lastSubmission === null) {
      return throwError(() => new Error('There is no reservation to retry.'));
    }
    return this.send(this.lastSubmission);
  }

  errorMessage(error: unknown): string {
    if (error instanceof HttpErrorResponse) {
      const body: unknown = error.error;
      if (typeof body === 'object' && body !== null && 'message' in body
          && typeof body.message === 'string') {
        return body.message;
      }
      return 'The reservation service could not complete the request.';
    }
    return error instanceof Error ? error.message : 'The reservation request failed.';
  }

  private send(submission: { key: string; request: ReservationRequest }): Observable<ReservationResponse> {
    return this.http.post<ReservationResponse>(
      `${this.baseUrl}/reservations`, submission.request,
      { headers: new HttpHeaders({ 'Idempotency-Key': submission.key }) }
    );
  }
}
