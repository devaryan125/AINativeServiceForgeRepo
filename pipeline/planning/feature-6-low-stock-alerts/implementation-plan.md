# Feature 6 — Low Stock Alerts for Critical Parts — Implementation Plan

**Status:** Proposed (awaiting design approval)

**Feature:** Alert dispatchers when critical parts fall below threshold with visual distinction and count badge

**Related specification:** [Feature 6 — Low Stock Alerts for Critical Parts](../../features/feature-6-low-stock-alerts.md)

**Dependencies:**
- Feature 5 Decision 1 (LOW_STOCK_THRESHOLD constant in PartsReservationService) - reuses same threshold value and < comparison logic
- Feature 5 (Low Stock Warning Indicator) - extends existing low-stock display and API patterns
- Feature 2 (Parts Stock and Reservation) - uses StockSummary DTO and parts list UI

---

## Affected Paths

### Backend (Modified)
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` - Add CRITICAL_PART_IDS constant and getCriticalLowStock() method
- `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java` - Add GET /api/parts/critical-low-stock endpoint
- `backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java` - Add critical filtering tests

### Frontend (Modified)
- `frontend/src/app/services/parts-reservation.service.ts` - Add criticalLowStock() method
- `frontend/src/app/parts-reservation/parts-reservation.component.ts` - Add critical tracking Set, badge count, and icon color logic
- `frontend/src/app/parts-reservation/parts-reservation.component.html` - Add badge display and modify icon for critical parts
- `frontend/src/app/parts-reservation/parts-reservation.component.css` - Add badge styles and critical warning color
- `frontend/src/app/parts-reservation/parts-reservation.component.spec.ts` - Add badge and critical icon tests

---

## API/Data Changes

### New Endpoints

**GET /api/parts/critical-low-stock**
- Request: None (no parameters)
- Response: `List<StockSummary>` (200)
- Purpose: Return only critical parts where available < LOW_STOCK_THRESHOLD
- Behavior: Filters getAllStock() to parts in CRITICAL_PART_IDS with available < threshold
- Response shape: Same StockSummary structure as existing endpoints

### Data Model Changes

**PartsReservationService.java**
- New constant: `private static final Set<Long> CRITICAL_PART_IDS = Set.of(101L, 103L);`
- New method: `List<StockSummary> getCriticalLowStock()`
- Logic: `getAllStock().stream().filter(stock -> CRITICAL_PART_IDS.contains(stock.partId()) && stock.available() < LOW_STOCK_THRESHOLD).toList()`

**Frontend Component State**
- New field: `criticalLowStockPartIds: Set<number> = new Set();` - tracks which parts are critical AND low stock
- New field: `criticalAlertCount: number = 0;` - count for badge display
- Modified logic: `isLowStock()` returns true for any low-stock part (critical or non-critical)
- New method: `isCriticalLowStock(partId: number): boolean` - returns true for critical low-stock parts only

---

## Task Breakdown

### Task 1: Backend Critical Parts Constant and Service Method
- Add `CRITICAL_PART_IDS` constant to PartsReservationService (Set<Long> containing 101L, 103L)
- Add `getCriticalLowStock()` method that filters getAllStock() to critical parts with available < threshold
- Use same LOW_STOCK_THRESHOLD constant from Feature 5 (threshold = 5)
- **Dependencies:** None (extends existing service)
- **Can parallelize:** No (foundation for other tasks)
- **Validation:** Method returns empty list when no critical parts are low; returns only critical parts below threshold

### Task 2: Backend Critical Low-Stock API Endpoint
- Add `GET /api/parts/critical-low-stock` to PartsReservationController
- Call `reservationService.getCriticalLowStock()` and return as `ResponseEntity<List<StockSummary>>`
- Return 200 with JSON array (empty array if no critical low-stock parts)
- **Dependencies:** Task 1
- **Can parallelize:** No
- **Validation:** Endpoint responds with 200; returns StockSummary list matching service filter

### Task 3: Frontend Critical Low-Stock Service Method
- Add `criticalLowStock(): Observable<StockSummary[]>` to PartsReservationService
- Call `${this.baseUrl}/parts/critical-low-stock` via HttpClient
- **Dependencies:** Task 2 (backend endpoint must exist)
- **Can parallelize:** No
- **Validation:** Service method successfully fetches critical low-stock list from backend

### Task 4: Frontend Component Critical Tracking and Badge Logic
- Add `criticalLowStockPartIds: Set<number>` to component state
- Add `criticalAlertCount: number` to component state
- Modify `loadParts()` to use `forkJoin` with three parallel calls: allStock, lowStock, criticalLowStock
- Update component on success: build criticalLowStockPartIds Set, calculate criticalAlertCount as Set size
- Add `isCriticalLowStock(partId: number): boolean` method checking Set membership
- **Dependencies:** Task 3
- **Can parallelize:** No
- **Validation:** Component correctly tracks critical low-stock part IDs; badge count matches API response length

### Task 5: Frontend UI Badge and Icon Distinction
- Add badge element to component header/toolbar showing `criticalAlertCount`
- Badge visibility: show when count > 0, hide or show "0" when count = 0 (per spec flexibility)
- Modify existing warning icon to use red color (#dc2626) when `isCriticalLowStock(partId)` returns true
- Keep amber color (#f59e0b) for non-critical low-stock parts (existing behavior)
- Badge styling: red background, white text, circular or rounded pill, prominent placement
- **Dependencies:** Task 4
- **Can parallelize:** No
- **Validation:** Badge displays correct count; critical parts show red icon; non-critical low-stock show amber icon

### Task 6: Backend Acceptance Tests
- Test critical parts filtering: parts 101 and 103 (critical) with available < 5 included; part 102 (non-critical) with available < 5 excluded
- Test critical but not low excluded: part 101 (critical) with available >= 5 excluded from critical-low-stock
- Test multiple critical low parts: mix of critical/non-critical parts returns only critical with available < 5
- Test empty lists: no critical parts returns empty array; all critical parts adequate stock returns empty array
- Test response shape consistency: StockSummary structure matches GET /api/parts
- Test boundary: available = threshold excluded (strict < logic from Feature 5)
- **Dependencies:** Tasks 1, 2
- **Can parallelize:** Yes (can run while frontend is being developed)
- **Validation:** All 15 acceptance criteria pass; boundary and edge cases covered

### Task 7: Frontend Component and Badge Tests
- Test badge displays count: mock 2 critical low-stock parts, verify badge shows "2"
- Test badge shows zero: mock no critical low-stock parts, verify badge hidden or shows "0"
- Test badge updates on refresh: simulate reservation reducing critical part below threshold, verify count increments
- Test icon color distinction: mock critical part 101 and non-critical part 102 both low stock, verify 101 shows red, 102 shows amber
- Test critical icon only for critical low: mock critical part 101 with available >= threshold, verify no warning icon
- Test parallel loading: verify three API calls (allStock, lowStock, criticalLowStock) happen in forkJoin
- **Dependencies:** Tasks 4, 5
- **Can parallelize:** Yes (can run in parallel with backend tests)
- **Validation:** All component tests pass; badge and icon logic correct; refresh behavior works

---

## Tradeoffs

### Chosen: Hardcoded Critical Parts List in Java Constant
**Why:** Spec explicitly requires "backend constant list of critical part IDs" and excludes "user-configurable critical part lists" from scope. Simple Set.of(101L, 103L) in service layer.  
**Alternative:** Store critical parts in MockDataStore or configuration file - rejected because spec says constant and training boilerplate doesn't need persistence.  
**Impact:** Critical parts list fixed at compile time. If dispatchers need to change critical parts, code must be modified and redeployed. Acceptable for training boilerplate; production would need database or config management.

### Chosen: Three Parallel API Calls (allStock, lowStock, criticalLowStock)
**Why:** Keeps existing Feature 5 pattern of parallel forkJoin loading; adds third call without changing architecture. Each endpoint is single-purpose and RESTful.  
**Alternative:** Add `isCritical` boolean to StockSummary and use single endpoint - rejected because it would modify existing DTO shape and break Feature 5 consumers.  
**Impact:** Fetches overlapping data (critical low-stock parts are subset of low-stock parts, which are subset of all parts). Network overhead minimal for mock data with ~3 parts. Acceptable trade-off for clean separation and reuse of Feature 5 pattern.

### Chosen: Red (#dc2626) for Critical, Amber (#f59e0b) for Non-Critical
**Why:** Industry standard: red signals urgency/priority requiring immediate attention; amber signals caution/awareness. Matches dispatcher mental model (critical parts need prioritized restocking).  
**Alternative:** Different icons instead of colors (bell vs triangle) - rejected because color is faster to scan visually; universal warning triangle works for both.  
**Impact:** Color-blind users may not distinguish red from amber. Mitigation: aria-label already provides screen reader support; both use same warning triangle shape; badge provides count context.

### Chosen: Badge in Component Header vs Separate Dashboard Widget
**Why:** Spec says "frontend header or dashboard" - choosing header placement because parts-reservation component is the primary inventory view. Badge is contextually relevant where dispatchers are already viewing parts.  
**Alternative:** Create separate dashboard component with alert summary - rejected as out of scope; spec focuses on extending existing parts list.  
**Impact:** Badge only visible when viewing parts-reservation component. If users navigate away, they won't see alert count. Acceptable for MVP; future feature could add global header badge across all views.

---

## Risks

### Risk: Critical Parts Constant Out of Sync with Actual Inventory
**Impact:** If CRITICAL_PART_IDS contains part IDs that don't exist in MockDataStore seed data, endpoint silently returns fewer results. If new critical parts are added to inventory but not to constant, they won't be tracked.  
**Mitigation:** 
- Document critical parts list in both PartsReservationService comment and Feature 6 decisions
- Backend tests explicitly verify parts 101 and 103 exist and are critical
- Acceptance tests cover "critical part ID in constant but doesn't exist" edge case (spec AC #38)
- Comment in MockDataStore seed data marks which parts are critical

### Risk: Three API Calls May Have Inconsistent Snapshots
**Impact:** If a reservation happens between allStock, lowStock, and criticalLowStock calls, frontend may display inconsistent state (e.g., part shows as low-stock but badge count doesn't match).  
**Mitigation:**
- Accept as known limitation (documented in Feature 5 Decision 7 - no backend synchronization for mock data)
- loadParts() refreshes all three lists together after each reservation, minimizing window for inconsistency
- Production migration would use database transaction or backend caching to ensure snapshot consistency

### Risk: Badge Count Becomes Stale After Reservation
**Impact:** If reservation reduces a critical part below threshold, badge won't update until user manually refreshes or makes another reservation.  
**Mitigation:**
- Component already calls loadParts() after successful reservation (Feature 5 pattern)
- This automatically refreshes allStock, lowStock, and criticalLowStock, updating badge
- Explicit "Refresh parts" button available for manual update
- Real-time WebSocket updates explicitly out of scope per spec

### Risk: Modifying Existing Warning Icon Logic May Break Feature 5
**Impact:** Adding conditional red/amber color logic to existing warning indicator could inadvertently break non-critical low-stock warning display.  
**Mitigation:**
- Keep existing `lowStockPartIds` Set unchanged (tracks all low-stock parts)
- Add new `criticalLowStockPartIds` Set (tracks critical low-stock parts only)
- Icon display logic: if isCriticalLowStock(partId) → red; else if isLowStock(partId) → amber
- Comprehensive tests verify both critical (red) and non-critical (amber) icons display correctly
- Run Feature 5 regression tests to ensure non-critical low-stock indicators still work

### Risk: Badge with High Count (> 99) May Overflow UI
**Impact:** If many critical parts are low stock, badge text may overflow or wrap, breaking layout.  
**Mitigation:**
- Spec says "Display actual number (e.g., '12'); no truncation needed for training boilerplate" (Edge Case: Badge with count > 9)
- CSS ensures badge has adequate width and horizontal padding
- For this training boilerplate with 3 total parts, count will never exceed single digits
- Production implementation could add truncation (e.g., "9+") if needed

---

## Test Approach

### Backend Unit Tests (PartsReservationAcceptanceTest.java)

**DoD 1: Critical parts list exists**
- Test: Verify CRITICAL_PART_IDS constant is accessible and contains expected part IDs (101L, 103L)
- Assert: Set.of(101L, 103L) equals actual constant value

**DoD 2: Critical low-stock endpoint exists**
- Test: GET /api/parts/critical-low-stock returns 200 status
- Assert: Response is valid JSON array of StockSummary objects

**DoD 3: Critical filtering (critical + low stock included)**
- Test: Part 101 (critical) with available = 3 and threshold = 5; part 102 (non-critical) with available = 3
- Assert: GET /api/parts/critical-low-stock includes part 101 only

**DoD 4: Non-critical excluded (even if low stock)**
- Test: Part 102 (non-critical) with available = 2 and threshold = 5
- Assert: GET /api/parts/critical-low-stock does NOT include part 102

**DoD 5: Critical but not low excluded**
- Test: Part 101 (critical) with available = 10 and threshold = 5
- Assert: GET /api/parts/critical-low-stock does NOT include part 101

**DoD 6: Multiple critical low parts**
- Test: Parts 101 and 103 (critical) with available = 2 and 3; part 102 (non-critical) with available = 1; threshold = 5
- Assert: Response includes exactly parts 101 and 103 (count = 2)

**DoD 7: Empty critical list**
- Test: Mock scenario where no parts are marked critical
- Assert: Response is empty array []

**DoD 8: All critical parts adequate stock**
- Test: Parts 101 and 103 (critical) with available = 10 and 15; threshold = 5
- Assert: Response is empty array []

**DoD 14: Response shape consistency**
- Test: Verify response contains partId, onHand, reserved, available, lastUpdated fields
- Assert: Structure matches StockSummary from GET /api/parts

**DoD 15: Threshold reuse**
- Test: Verify getCriticalLowStock() uses LOW_STOCK_THRESHOLD = 5 (same constant as Feature 5)
- Assert: Part with available = 4 included; available = 5 excluded (strict < logic)

**Edge Cases:**
- Part critical with available = threshold: excluded (boundary test)
- Part critical with available = 0: included
- Critical part ID in constant but doesn't exist in inventory: silently ignored

### Frontend Component Tests (parts-reservation.component.spec.ts)

**DoD 9: Badge displays count**
- Test: Mock criticalLowStock() returning 2 parts
- Assert: Badge element displays "2"

**DoD 10: Badge shows zero**
- Test: Mock criticalLowStock() returning empty array
- Assert: Badge is hidden OR displays "0" (implementation choice allowed by spec)

**DoD 11: Badge updates on refresh**
- Test: Initial state has 1 critical low-stock part; simulate reservation reducing another critical part below threshold; call loadParts()
- Assert: Badge count changes from 1 to 2

**DoD 12: Visual distinction in list**
- Test: Mock lowStock() returning parts 101 and 102; mock criticalLowStock() returning part 101 only
- Assert: Part 101 has red warning icon; part 102 has amber warning icon

**DoD 13: Critical icon only for critical low parts**
- Test: Mock criticalLowStock() returning empty array (part 101 not low stock)
- Assert: Part 101 has no warning icon

**Icon Color Logic:**
- Test: isCriticalLowStock(101) = true → verify CSS class or inline style applies red color
- Test: isCriticalLowStock(102) = false, isLowStock(102) = true → verify amber color
- Test: Part with adequate stock → no icon displayed

**Parallel Loading:**
- Test: Verify forkJoin combines allStock(), lowStock(), and criticalLowStock() observables
- Test: Verify all three API methods called on component init
- Test: Verify error in one API call doesn't crash component (error handling)

### Acceptance Test (End-to-End via Backend Tests)

Scenario: Critical part falls below threshold after reservation
1. Seed parts: 101 (critical, available = 6), 102 (non-critical, available = 3), 103 (critical, available = 10)
2. Verify GET /api/parts/critical-low-stock returns empty array (no critical parts below 5)
3. Reserve 3 units of part 101 for a job
4. Verify part 101 now has available = 3 (below threshold)
5. Verify GET /api/parts/critical-low-stock returns [part 101]
6. Frontend simulation: loadParts() updates badge to show count = 1

---

## Open Decisions

### Decision 1: Badge Visibility When Count = 0
**Options:** 
- Hide badge entirely (cleaner UI, no visual noise)
- Show badge with "0" (consistent presence, users know feature is working)
**Recommendation:** Hide badge when count = 0 (less clutter; badge appearance signals action needed)  
**Needs:** Human confirmation or accept recommendation as default

### Decision 2: Badge Placement Location
**Options:**
- Above parts table (between "Refresh parts" button and table)
- In component header (top-left near "Parts Reservation" title)
- Next to "Refresh parts" button (contextually related)
**Recommendation:** Above parts table, centered or left-aligned, with label "Critical low stock alerts: N"  
**Needs:** Human approval or accept recommendation

### Decision 3: Which Parts Are Critical (IDs to Include in Constant)
**Current assumption:** Parts 101 and 103 are critical (based on typical training data seeding)  
**Question:** Confirm which part IDs should be in CRITICAL_PART_IDS constant  
**Impact:** Must match parts that actually exist in MockDataStore seed data  
**Needs:** Verification of MockDataStore seed data or accept parts 101 and 103 as default

---

## Success Criteria

- All 15 acceptance criteria from Feature 6 spec pass
- Backend tests verify critical filtering with mixed critical/non-critical parts
- Backend tests verify boundary cases (available = threshold excluded)
- Backend tests verify empty list cases (no critical parts; all adequate stock)
- Frontend tests verify badge displays correct count and updates on refresh
- Frontend tests verify icon color distinction (red for critical, amber for non-critical)
- Frontend tests verify parallel loading with three API calls
- Code review passes with Ship verdict
- No regressions in Feature 5 (non-critical low-stock indicators still work)
- Feature 5 tests continue to pass (regression suite)
