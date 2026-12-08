import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FormsModule } from '@angular/forms';
import { of } from 'rxjs';
import { environment } from '../../environments/environment';
import { Job } from '../models/job.model';
import { StockSummary } from '../models/reservation.model';
import { TechnicianService } from '../services/technician.service';
import { PartsReservationComponent } from './parts-reservation.component';

describe('PartsReservationComponent', () => {
  let fixture: ComponentFixture<PartsReservationComponent>;
  let component: PartsReservationComponent;
  let http: HttpTestingController;

  const jobs: Job[] = [
    { id: 1, technicianId: 1, customerName: 'Scheduled Customer', status: 'SCHEDULED',
      startTime: '2030-01-01T10:00:00', endTime: '2030-01-01T11:00:00' },
    { id: 2, technicianId: 1, customerName: 'Completed Customer', status: 'COMPLETED',
      startTime: '2030-01-01T12:00:00', endTime: '2030-01-01T13:00:00' }
  ];
  const stock: StockSummary[] = [
    { partId: 101, onHand: 10, reserved: 0, available: 10 },
    { partId: 103, onHand: 0, reserved: 0, available: 0 }
  ];

  function button(label: string): HTMLButtonElement {
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    const match = buttons.find(item => item.textContent?.trim() === label);
    if (!match) throw new Error(`Button not found: ${label}`);
    return match;
  }

  function loadInitialStock(): void {
    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush(stock);
    fixture.detectChanges();
  }

  function prepareRequest(): void {
    component.jobId = 1;
    component.partId = 101;
    component.quantity = 2;
    fixture.detectChanges();
  }

  function firstStockRow(): string[] {
    const cells = fixture.nativeElement.querySelectorAll('tbody tr:first-child td') as NodeListOf<HTMLElement>;
    return Array.from(cells, cell => cell.textContent?.trim() ?? '');
  }

  beforeEach(async () => {
    const technicians = jasmine.createSpyObj<TechnicianService>('TechnicianService',
      ['getTechnicians', 'getJobsForTechnician']);
    technicians.getTechnicians.and.returnValue(of([{ id: 1, name: 'Technician', region: 'North' }]));
    technicians.getJobsForTechnician.and.returnValue(of(jobs));
    await TestBed.configureTestingModule({
      declarations: [PartsReservationComponent],
      imports: [FormsModule, HttpClientTestingModule],
      providers: [{ provide: TechnicianService, useValue: technicians }]
    }).compileComponents();
    fixture = TestBed.createComponent(PartsReservationComponent);
    component = fixture.componentInstance;
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('renders scheduled jobs and stock, then displays success and refreshed stock', () => {
    loadInitialStock();
    const page: HTMLElement = fixture.nativeElement;
    expect(page.textContent).toContain('Scheduled Customer');
    expect(page.textContent).not.toContain('Completed Customer');
    expect(page.textContent).toContain('Out of stock');
    expect(page.textContent).toContain('Available');
    expect(firstStockRow()).toEqual(['101', '10', '0', '10', 'Available', 'Use part 101']);

    prepareRequest();
    button('Reserve').click();
    const reservation = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    expect(reservation.request.body).toEqual({ partId: 101, jobId: 1, quantity: 2 });
    expect(reservation.request.headers.get('Idempotency-Key')).toBeTruthy();
    reservation.flush({ partId: 101, jobId: 1, requestedQuantity: 2, reservedQuantity: 2,
      unfilledQuantity: 0, outcome: 'RESERVED' }, { status: 201, statusText: 'Created' });
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 2, available: 8 }, stock[1]
    ]);
    fixture.detectChanges();
    expect(page.textContent).toContain('RESERVED: 2 reserved');
    expect(firstStockRow()).toEqual(['101', '10', '2', '8', 'Available', 'Use part 101']);
  });

  it('shows rejection and reuses the retry key but gives a new submission a new key', () => {
    spyOn(globalThis.crypto, 'randomUUID').and.returnValues(
      '00000000-0000-4000-8000-000000000001',
      '00000000-0000-4000-8000-000000000002'
    );
    loadInitialStock();
    prepareRequest();
    button('Reserve').click();
    const first = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    const firstKey = first.request.headers.get('Idempotency-Key');
    first.flush({ message: 'Insufficient stock' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Insufficient stock');
    expect(fixture.nativeElement.textContent).not.toContain('RESERVED:');

    button('Retry last request').click();
    const retry = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    expect(retry.request.headers.get('Idempotency-Key')).toBe(firstKey);
    expect(retry.request.body).toEqual(first.request.body);
    retry.flush({ message: 'Insufficient stock' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();

    button('Reserve').click();
    const next = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    expect(next.request.headers.get('Idempotency-Key')).not.toBe(firstKey);
    next.flush({ message: 'Insufficient stock' }, { status: 409, statusText: 'Conflict' });
  });

  it('shows invalid input without sending a reservation or showing success', () => {
    loadInitialStock();
    prepareRequest();
    component.quantity = 0;
    button('Reserve').click();
    fixture.detectChanges();
    http.expectNone(`${environment.apiBaseUrl}/reservations`);
    expect(fixture.nativeElement.textContent).toContain('positive whole quantity');
    expect(fixture.nativeElement.textContent).not.toContain('RESERVED:');
  });

  it('reports a failed refresh without displaying stale stock as current', () => {
    loadInitialStock();
    button('Refresh parts').click();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 10, available: 0 }, stock[1]
    ]);
    fixture.detectChanges();
    expect(firstStockRow()).toEqual(['101', '10', '10', '0', 'Out of stock', 'Use part 101']);

    button('Refresh parts').click();
    http.expectOne(`${environment.apiBaseUrl}/parts`)
      .flush({ message: 'Stock unavailable' }, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    expect(page.textContent).toContain('Could not load parts: Stock unavailable');
    expect(page.querySelector('tbody')).toBeNull();
  });
});
