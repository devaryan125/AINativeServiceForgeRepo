# Feature 5 Decisions — Low Stock Warning Indicator

**Feature:** Low Stock Warning Indicator  
**Spec:** pipeline/features/feature-5-low-stock-warning.md  
**Implementation Plan:** pipeline/planning/feature-5-low-stock-warning/implementation-plan.md  
**Commit:** f652c82  
**Approval Date:** 2026-12-13  
**Approved By:** Human (completion gate)

---

## Decision 1: Threshold as Backend Constant

**Decision:** LOW_STOCK_THRESHOLD defined as `private static final int LOW_STOCK_THRESHOLD = 5;` in PartsReservationService.

**Rationale:**
- Business logic belongs in service layer, not controller or data layer
- Single source of truth for threshold value
- Encapsulation: service controls threshold and low-stock logic
- Testability: easy to test threshold behavior through service methods
- Future flexibility: if threshold becomes configurable, service is right place for injection

**Location:** `backend/src/main/java/com/serviceforge/service/PartsReservationService.java:14`

**Alternative Considered:** Application.properties or configuration file - rejected as out of scope per spec (not runtime-configurable).

**Impact on Future Features:** Any feature needing low-stock logic should reference this constant or call getLowStock() method, not duplicate threshold value.

---

## Decision 2: Strictly Less Than (<) Boundary Logic

**Decision:** Low-stock determination uses strictly less than operator: `available < LOW_STOCK_THRESHOLD`

**Rationale:**
- Spec requirement: "Parts with available quantity strictly less than threshold are included"
- Clear boundary: threshold=5 means 4 or fewer is low; 5 or more is acceptable
- Industry standard: "below threshold" means strictly less than in monitoring systems
- Defensive inventory: reaching exactly 5 means you're at safety level, not below it

**Implementation:** `getAllStock().stream().filter(stock -> stock.available() < LOW_STOCK_THRESHOLD).toList()`

**Test Coverage:** Comprehensive boundary tests verify available=4 included, 5 excluded, 6 excluded.

**Impact on Future Features:** Any threshold-based alerts or warnings should follow this strict < pattern for consistency.

---

## Decision 3: Available vs On-Hand Quantity

**Decision:** Low-stock determination uses available quantity, not on-hand quantity.

**Rationale:**
- Available = on-hand - reserved is the true stock available for new reservations
- On-hand includes stock already committed to jobs (reserved)
- Using on-hand would show false availability
- Spec requirement: AC #9 explicitly tests this distinction

**Example:** Part with onHand=10, reserved=7, available=3 is low-stock because available (3) < threshold (5), even though onHand (10) > threshold.

**Implementation:** Reuses getAllStock() which already calculates available correctly.

**Impact on Future Features:** All inventory-related features should use available quantity for decision-making, not on-hand. On-hand is for reporting only.

---

## Decision 4: Parallel Loading with forkJoin

**Decision:** Frontend loads all parts and low-stock parts in parallel using RxJS forkJoin.

**Rationale:**
- Parallel loading: both API calls happen simultaneously, no sequential delay
- Efficient: total time = max(allStock time, lowStock time), not sum
- Simple state management: component stores both lists, refreshes together
- Acceptable for MVP: two GET requests are lightweight
- No stale data risk: each reservation immediately refreshes both lists

**Implementation:**
```typescript
forkJoin({
  all: this.reservations.allStock(),
  lowStock: this.reservations.lowStock()
}).subscribe(...)
```

**Trade-off Accepted:** Fetches some duplicate data (low-stock parts are subset of all parts). Alternative would be single endpoint with isLowStock flag, but adds complexity. Accepted for training boilerplate with ~3 parts.

**Impact on Future Features:** This pattern (parallel loading of list + filtered subset) can be reused for other inventory views. If performance becomes issue with many parts, revisit with single endpoint.

---

## Decision 5: Set-Based Low-Stock Tracking

**Decision:** Frontend tracks low-stock part IDs in a Set<number> for O(1) lookup.

**Rationale:**
- Efficient lookup: Set.has(partId) is O(1), allows fast isLowStock() checks in template
- Clear separation: lowStockPartIds Set contains IDs, parts array contains full data
- Simple refresh: rebuild Set on each load, no incremental update complexity
- Memory efficient: Set stores only IDs, not full StockSummary objects

**Implementation:**
```typescript
lowStockPartIds: Set<number> = new Set();
// On load:
this.lowStockPartIds = new Set(lowStock.map(p => p.partId));
// In template:
*ngIf="isLowStock(part.partId)"
```

**Alternative Considered:** Add isLowStock boolean to StockSummary objects - rejected because it would require modifying backend DTO and existing endpoint.

**Impact on Future Features:** This Set-based tracking pattern can be reused for other binary states (e.g., expired parts, backordered parts).

---

## Decision 6: Warning Indicator Design

**Decision:** Use warning triangle emoji (⚠️) with amber color (#f59e0b), placed before Part ID, with aria-label for accessibility.

**Rationale:**
- Universal symbol: warning triangle recognized internationally
- High visibility: amber/yellow stands out without being alarming (not red)
- Placement: before Part ID makes it first thing users see when scanning
- Non-intrusive: doesn't disrupt existing column layout
- Accessible: aria-label provides screen reader support
- Simple: no external icon library dependencies

**Implementation:**
```html
<span *ngIf="isLowStock(part.partId)" 
      class="low-stock-warning" 
      aria-label="Low stock warning"
      title="Available quantity is below threshold">⚠️</span>
```

**CSS:**
```css
.low-stock-warning {
  color: #f59e0b;
  margin-right: 4px;
  font-size: 1.1em;
}
```

**Alternative Considered:** Red badge with "LOW STOCK" text - rejected as too prominent and clutters UI.

**Impact on Future Features:** This warning indicator pattern (emoji + aria-label + tooltip) can be extended for other alerts (e.g., expired parts, overdue jobs).

---

## Decision 7: No Backend Synchronization (Training Boilerplate Context)

**Decision:** getLowStock() calls getAllStock() without synchronization or locking.

**Rationale:**
- Training boilerplate context: single-user mock data scenarios
- In-memory MockDataStore: no database transactions needed
- Acceptable race condition risk: mock data not accessed concurrently in practice
- Keeps implementation simple and focused on feature functionality

**Known Limitation:** Concurrent modifications could cause stale low-stock results. Documented in code review (Finding #2).

**Production Migration Note:** If migrating to production with real database:
- Use database transactions to ensure snapshot consistency
- Or add synchronization around getAllStock() reads
- Or implement server-side caching with invalidation

**Impact on Future Features:** All mock-data features accept this limitation. Document production migration requirements if adding concurrent user support.

---

## Decision 8: Response Shape Reuse

**Decision:** GET /api/parts/low-stock returns same StockSummary DTO shape as GET /api/parts.

**Rationale:**
- Spec requirement: "using the same StockSummary shape"
- Consistency: same structure simplifies frontend TypeScript interfaces
- No new DTO needed: leverages existing StockSummary record
- Simple implementation: just filter existing list

**Implementation:** Controller returns `ResponseEntity<List<StockSummary>>`

**Impact on Future Features:** Any parts-related endpoints should reuse StockSummary where possible for consistency.

---

## Lessons Learned

### What Worked Well
1. **Parallel forkJoin loading** - clean, efficient, easy to understand
2. **Set-based tracking** - O(1) lookup performance, clear separation of concerns
3. **Reusing existing DTO** - avoided unnecessary abstraction
4. **Comprehensive boundary tests** - caught threshold logic early
5. **Service layer constant** - proper encapsulation of business rule

### Challenges Encountered
1. **Code review identified race conditions** - theoretical in mock data, but documented for production
2. **Data redundancy from two endpoints** - accepted trade-off for simplicity
3. **Frontend/backend snapshot consistency** - not guaranteed with parallel calls, documented

### Recommendations for Similar Features
1. Start with simple two-endpoint approach (filtered list separate from full list)
2. Use Set for binary state tracking (is/isn't in special category)
3. Place business constants in service layer, not controller or data layer
4. Write comprehensive boundary tests (threshold-1, threshold, threshold+1)
5. Test available vs on-hand distinction explicitly
6. Document production migration considerations up front

---

## References

- **Spec:** pipeline/features/feature-5-low-stock-warning.md
- **Implementation Plan:** pipeline/planning/feature-5-low-stock-warning/implementation-plan.md
- **Code Review:** docs/reviews/feature-5-review.md
- **Tests:** 
  - Backend: backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java
  - Frontend: frontend/src/app/parts-reservation/parts-reservation.component.spec.ts
- **Traceability:** pipeline/runs/feature-5-run-001/verification/traceability.md

---

**Approved for shipping:** 2026-12-13  
**Ship decision recorded in:** pipeline/runs/feature-5-run-001/state.json
