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
    { partId: 101, onHand: 10, reserved: 0, available: 10, lastUpdated: '2024-01-15T10:00:00' },
    { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: '2024-01-15T09:00:00' }
  ];

  function button(label: string): HTMLButtonElement {
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    const match = buttons.find(item => item.textContent?.trim() === label);
    if (!match) throw new Error(`Button not found: ${label}`);
    return match;
  }

  function loadInitialStock(lowStock: StockSummary[] = []): void {
    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush(stock);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush(lowStock);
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
    expect(firstStockRow()).toEqual(['101', '10', '0', '10', '2024-01-15 10:00', 'Available', 'Use part 101']);

    prepareRequest();
    button('Reserve').click();
    const reservation = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    expect(reservation.request.body).toEqual({ partId: 101, jobId: 1, quantity: 2 });
    expect(reservation.request.headers.get('Idempotency-Key')).toBeTruthy();
    reservation.flush({ partId: 101, jobId: 1, requestedQuantity: 2, reservedQuantity: 2,
      unfilledQuantity: 0, outcome: 'RESERVED' }, { status: 201, statusText: 'Created' });
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 2, available: 8, lastUpdated: '2024-01-15T10:30:00' }, stock[1]
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();
    expect(page.textContent).toContain('RESERVED: 2 reserved');
    expect(firstStockRow()).toEqual(['101', '10', '2', '8', '2024-01-15 10:30', 'Available', 'Use part 101']);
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
      { partId: 101, onHand: 10, reserved: 10, available: 0, lastUpdated: '2024-01-15T11:00:00' }, stock[1]
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();
    expect(firstStockRow()).toEqual(['101', '10', '10', '0', '2024-01-15 11:00', 'Out of stock', 'Use part 101']);

    button('Refresh parts').click();
    const failedParts = http.expectOne(`${environment.apiBaseUrl}/parts`);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`);
    // forkJoin fails when any observable fails, cancelling the other request
    failedParts.flush({ message: 'Stock unavailable' }, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    expect(page.textContent).toContain('Could not load parts: Stock unavailable');
    expect(page.querySelector('tbody')).toBeNull();
  });

  // Feature 4: Last Updated Timestamp Tests

  it('displays lastUpdated column in parts table', () => {
    loadInitialStock();
    const headers = Array.from(fixture.nativeElement.querySelectorAll('thead th')) as HTMLElement[];
    const headerTexts = headers.map(h => h.textContent?.trim());
    expect(headerTexts).toContain('Last Updated');
  });

  it('displays formatted timestamp for each part', () => {
    loadInitialStock();
    const rows = fixture.nativeElement.querySelectorAll('tbody tr') as NodeListOf<HTMLElement>;
    expect(rows.length).toBe(2);

    // First row: Part 101 with timestamp '2024-01-15T10:00:00'
    const row1Cells = Array.from(rows[0].querySelectorAll('td')) as HTMLElement[];
    const row1Timestamp = row1Cells[4].textContent?.trim(); // Last Updated is 5th column (index 4)
    expect(row1Timestamp).toBe('2024-01-15 10:00');

    // Second row: Part 103 with timestamp '2024-01-15T09:00:00'
    const row2Cells = Array.from(rows[1].querySelectorAll('td')) as HTMLElement[];
    const row2Timestamp = row2Cells[4].textContent?.trim();
    expect(row2Timestamp).toBe('2024-01-15 09:00');
  });

  it('updates displayed timestamp after successful reservation', () => {
    loadInitialStock();

    // Initial timestamp should be '2024-01-15 10:00'
    expect(firstStockRow()[4]).toBe('2024-01-15 10:00');

    prepareRequest();
    button('Reserve').click();
    const reservation = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    reservation.flush({ partId: 101, jobId: 1, requestedQuantity: 2, reservedQuantity: 2,
      unfilledQuantity: 0, outcome: 'RESERVED' }, { status: 201, statusText: 'Created' });

    // Refresh returns updated timestamp
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 2, available: 8, lastUpdated: '2024-01-15T10:30:00' },
      stock[1]
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();

    // Updated timestamp should be '2024-01-15 10:30'
    expect(firstStockRow()[4]).toBe('2024-01-15 10:30');
  });

  it('handles missing lastUpdated gracefully', () => {
    // Load stock without lastUpdated field
    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 0, available: 10 }, // No lastUpdated
      { partId: 103, onHand: 0, reserved: 0, available: 0 }
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();

    // Should render without error (empty cell is acceptable)
    const rows = fixture.nativeElement.querySelectorAll('tbody tr') as NodeListOf<HTMLElement>;
    expect(rows.length).toBe(2);

    // Timestamp cell should exist but may be empty
    const row1Cells = Array.from(rows[0].querySelectorAll('td')) as HTMLElement[];
    expect(row1Cells.length).toBeGreaterThanOrEqual(5); // Should have at least 5 cells
    const timestampCell = row1Cells[4].textContent?.trim();
    // DatePipe returns empty string for null/undefined, which is acceptable
    expect(timestampCell).toBeDefined();
  });

  it('handles null lastUpdated gracefully', () => {
    // Load stock with explicit null lastUpdated
    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 0, available: 10, lastUpdated: null },
      { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: null }
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();

    // Should render without error
    const rows = fixture.nativeElement.querySelectorAll('tbody tr') as NodeListOf<HTMLElement>;
    expect(rows.length).toBe(2);

    // Timestamp cells should exist
    const row1Cells = Array.from(rows[0].querySelectorAll('td')) as HTMLElement[];
    expect(row1Cells.length).toBeGreaterThanOrEqual(5);
  });

  it('formats ISO 8601 timestamps correctly', () => {
    // Test with one specific ISO 8601 format
    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush([
      { partId: 101, onHand: 10, reserved: 0, available: 10, lastUpdated: '2024-01-15T14:30:00' }
    ]);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush([]);
    fixture.detectChanges();

    const row1Cells = Array.from(fixture.nativeElement.querySelectorAll('tbody tr:first-child td')) as HTMLElement[];
    const timestamp = row1Cells[4].textContent?.trim();
    expect(timestamp).toBe('2024-01-15 14:30');
  });

  // Feature 5: Low Stock Warning Indicator Tests

  it('displays warning indicator for low-stock part', () => {
    // AC #11: Indicator displayed for low-stock part
    const lowStockParts: StockSummary[] = [
      { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: '2024-01-15T09:00:00' }
    ];
    loadInitialStock(lowStockParts);

    // Check for warning indicator on Part 103 (second row)
    const rows = fixture.nativeElement.querySelectorAll('tbody tr') as NodeListOf<HTMLElement>;
    expect(rows.length).toBe(2);

    // Part 101 should NOT have warning
    expect(component.isLowStock(101)).toBe(false);

    // Part 103 should have warning
    expect(component.isLowStock(103)).toBe(true);
  });

  it('does not display indicator for non-low-stock part', () => {
    // AC #12: No indicator for non-low-stock part
    const lowStockParts: StockSummary[] = []; // Empty - no low stock
    loadInitialStock(lowStockParts);

    // Part 101 has 10 available, should not be low stock
    expect(component.isLowStock(101)).toBe(false);
    expect(component.lowStockPartIds.size).toBe(0);
  });

  it('updates indicators after reservation changes stock', () => {
    // AC #13: Indicators update after reservation
    // Initially, Part 101 is not low stock
    loadInitialStock([]);
    expect(component.isLowStock(101)).toBe(false);

    // Make a reservation that reduces Part 101 to low stock
    prepareRequest();
    component.quantity = 7; // Reserve 7, leaving 3 available (< 5)
    fixture.detectChanges();

    button('Reserve').click();
    const reservation = http.expectOne(`${environment.apiBaseUrl}/reservations`);
    reservation.flush({ partId: 101, jobId: 1, requestedQuantity: 7, reservedQuantity: 7,
      unfilledQuantity: 0, outcome: 'RESERVED' }, { status: 201, statusText: 'Created' });

    // Refresh should now show Part 101 as low stock
    const updatedStock: StockSummary[] = [
      { partId: 101, onHand: 10, reserved: 7, available: 3, lastUpdated: '2024-01-15T10:30:00' },
      stock[1]
    ];
    const lowStockAfter: StockSummary[] = [
      { partId: 101, onHand: 10, reserved: 7, available: 3, lastUpdated: '2024-01-15T10:30:00' },
      { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: '2024-01-15T09:00:00' }
    ];

    http.expectOne(`${environment.apiBaseUrl}/parts`).flush(updatedStock);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush(lowStockAfter);
    fixture.detectChanges();

    // Now Part 101 should be low stock
    expect(component.isLowStock(101)).toBe(true);
    expect(component.lowStockPartIds.has(101)).toBe(true);
  });

  it('loads both parts lists in parallel with forkJoin', () => {
    // Verify that forkJoin is used to load parts and low-stock in parallel
    fixture.detectChanges();

    // Both requests should be pending simultaneously
    const partsReq = http.expectOne(`${environment.apiBaseUrl}/parts`);
    const lowStockReq = http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`);

    // Flush them in any order (proves they were requested in parallel)
    lowStockReq.flush([stock[1]]);
    partsReq.flush(stock);
    fixture.detectChanges();

    expect(component.parts.length).toBe(2);
    expect(component.lowStockPartIds.size).toBe(1);
    expect(component.lowStockPartIds.has(103)).toBe(true);
  });

  it('clears indicators on error', () => {
    // Load initial data
    loadInitialStock([stock[1]]);
    expect(component.lowStockPartIds.size).toBe(1);

    // Trigger refresh that fails
    button('Refresh parts').click();
    const failedParts = http.expectOne(`${environment.apiBaseUrl}/parts`);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`);
    // forkJoin fails when any observable fails, cancelling the other request
    failedParts.flush({ message: 'Server error' }, { status: 500, statusText: 'Internal Server Error' });
    fixture.detectChanges();

    // Indicators should be cleared
    expect(component.parts.length).toBe(0);
    expect(component.lowStockPartIds.size).toBe(0);
    expect(component.partsError).toContain('Server error');
  });

  it('isLowStock method returns correct boolean', () => {
    // Test the isLowStock method directly
    component.lowStockPartIds = new Set([101, 103]);

    expect(component.isLowStock(101)).toBe(true);
    expect(component.isLowStock(102)).toBe(false);
    expect(component.isLowStock(103)).toBe(true);
    expect(component.isLowStock(999)).toBe(false);
  });

  it('handles low-stock API returning subset of parts', () => {
    // Verify only parts in low-stock response are marked as low
    const allParts: StockSummary[] = [
      { partId: 101, onHand: 10, reserved: 0, available: 10, lastUpdated: '2024-01-15T10:00:00' },
      { partId: 102, onHand: 3, reserved: 0, available: 3, lastUpdated: '2024-01-15T10:00:00' },
      { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: '2024-01-15T09:00:00' }
    ];
    const lowStockSubset: StockSummary[] = [
      { partId: 102, onHand: 3, reserved: 0, available: 3, lastUpdated: '2024-01-15T10:00:00' },
      { partId: 103, onHand: 0, reserved: 0, available: 0, lastUpdated: '2024-01-15T09:00:00' }
    ];

    fixture.detectChanges();
    http.expectOne(`${environment.apiBaseUrl}/parts`).flush(allParts);
    http.expectOne(`${environment.apiBaseUrl}/parts/low-stock`).flush(lowStockSubset);
    fixture.detectChanges();

    expect(component.parts.length).toBe(3);
    expect(component.isLowStock(101)).toBe(false);
    expect(component.isLowStock(102)).toBe(true);
    expect(component.isLowStock(103)).toBe(true);
    expect(component.lowStockPartIds.size).toBe(2);
  });
});

