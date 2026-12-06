import { Component, OnInit } from '@angular/core';
import { Observable } from 'rxjs';
import { Job } from '../models/job.model';
import { ReservationResponse, StockSummary } from '../models/reservation.model';
import { PartsReservationService } from '../services/parts-reservation.service';

@Component({
  selector: 'app-parts-reservation',
  templateUrl: './parts-reservation.component.html',
  styleUrls: ['./parts-reservation.component.css']
})
export class PartsReservationComponent implements OnInit {
  jobs: Job[] = [];
  jobId: number | null = null;
  partId: number | null = null;
  quantity: number | null = null;
  parts: StockSummary[] = [];
  result: ReservationResponse | null = null;
  error = '';
  partsError = '';
  loadingParts = false;
  busy = false;
  private partsRequest = 0;

  constructor(public reservations: PartsReservationService) {}

  ngOnInit(): void {
    this.loadJobs();
    this.loadParts();
  }

  loadParts(): void {
    const request = ++this.partsRequest;
    this.partsError = '';
    this.loadingParts = true;
    this.reservations.allStock().subscribe({
      next: parts => {
        if (request === this.partsRequest) {
          this.parts = parts;
          this.loadingParts = false;
        }
      },
      error: error => {
        if (request === this.partsRequest) {
          this.parts = [];
          this.partsError = this.reservations.errorMessage(error);
          this.loadingParts = false;
        }
      }
    });
  }

  selectPart(partId: number): void {
    this.partId = partId;
  }

  loadJobs(): void {
    this.error = '';
    this.reservations.scheduledJobs().subscribe({
      next: jobs => this.jobs = jobs,
      error: error => this.error = this.reservations.errorMessage(error)
    });
  }

  submit(): void {
    this.run(this.reservations.reserve(this.partId, this.jobId, this.quantity));
  }

  retry(): void {
    this.run(this.reservations.retry());
  }

  private run(request: Observable<ReservationResponse>): void {
    this.busy = true;
    this.result = null;
    this.error = '';
    request.subscribe({
      next: result => {
        this.result = result;
        this.busy = false;
        this.loadParts();
      },
      error: error => {
        this.error = this.reservations.errorMessage(error);
        this.busy = false;
      }
    });
  }
}
