# Feature 5 — Implementation Plan

**Status:** Design approved, ready for implementation

**Feature:** Display low stock warning indicators for parts with available quantity below threshold

**Dependencies:** 
- Feature 2 (Parts Stock and Reservation) - extends existing parts inventory API
- Feature 4 (Parts Last Updated Timestamp Display) - extends existing parts list UI

## Task Breakdown

| ID / Task | Owner | Depends on | Output | Estimate | Done check |
|---|---|---|---|---|---|
| T-01 / Add low-stock service method | Developer | None | PartsReservationService.getLowStock() returns filtered list; LOW_STOCK_THRESHOLD = 5 | 0.5–1 hour | Service method returns parts where available < 5; threshold constant defined |
| T-02 / Add low-stock API endpoint | Developer | T-01 | GET /api/parts/low-stock returns StockSummary list | 0.5 hour | Endpoint responds with 200 and JSON array of StockSummary |
| T-03 / Add frontend service method | Developer | T-02 | PartsReservationService.lowStock() calls API | 0.5 hour | Frontend service can fetch low-stock list from backend |
| T-04 / Update parts component logic | Developer | T-03 | Component loads low-stock list and determines which parts show indicator | 1–2 hours | Component tracks lowStockPartIds Set; isLowStock() method works; parallel loading with forkJoin |
| T-05 / Add warning indicator UI | Developer | T-04 | Parts table displays warning icon for low-stock parts | 1 hour | Warning icon appears before Part ID for low-stock parts; styling applied; accessible |
| T-06 / Backend acceptance tests | Tester | T-01, T-02 | Tests verify threshold boundaries and API response | 1–2 hours | Tests pass for boundary cases (4, 5, 6), edge cases (zero, all, none), response shape |
| T-07 / Frontend component tests | Tester | T-04, T-05 | Tests verify indicator display and refresh | 1–2 hours | Tests pass for indicator display logic, parallel loading, refresh behavior |
| T-08 / Review and approve | Reviewer | T-06, T-07 | Review report with Ship/No-Ship verdict | 0.5–1 hour | All acceptance criteria met; code quality acceptable; tests comprehensive |

**Total estimated effort:** 5–9 hours

## Key Design Decisions

### 1. Threshold Constant
- **Location:** `PartsReservationService.java`
- **Declaration:** `private static final int LOW_STOCK_THRESHOLD = 5;`
- **Rationale:** Business logic belongs in service layer, not controller or data layer

### 2. Low-Stock Filtering
- **Method:** `getLowStock()` in `PartsReservationService`
- **Implementation:** Stream filter over `getAllStock()` results
- **Logic:** `filter(stock -> stock.available() < LOW_STOCK_THRESHOLD)`
- **Rationale:** Reuse existing stock calculation; don't duplicate logic

### 3. API Endpoint
- **Path:** `GET /api/parts/low-stock`
- **Response:** `ResponseEntity<List<StockSummary>>`
- **Rationale:** RESTful collection endpoint; consistent with existing patterns

### 4. Frontend Detection
- **Strategy:** Call backend API; store part IDs in `Set<number>`
- **Lookup:** `isLowStock(partId)` checks Set membership (O(1))
- **Refresh:** Parallel loading with RxJS `forkJoin` on init and after reservations
- **Rationale:** Server-side threshold as single source of truth

### 5. Visual Indicator
- **Element:** Warning triangle emoji (⚠️)
- **Placement:** Before Part ID in table row
- **Styling:** Amber color (#f59e0b), 1.1em size, 4px margin
- **Accessibility:** aria-label and title attributes

## Affected Files

**Backend:**
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` - Add constant and method
- `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java` - Add endpoint
- `backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java` - Add tests

**Frontend:**
- `frontend/src/app/services/parts-reservation.service.ts` - Add lowStock() method
- `frontend/src/app/parts-reservation/parts-reservation.component.ts` - Add Set and logic
- `frontend/src/app/parts-reservation/parts-reservation.component.html` - Add indicator markup
- `frontend/src/app/parts-reservation/parts-reservation.component.css` - Add warning styles
- `frontend/src/app/parts-reservation/parts-reservation.component.spec.ts` - Add tests

## API Contract

### GET /api/parts/low-stock

**Request:**
```
GET /api/parts/low-stock HTTP/1.1
```

**Response (200 OK):**
```json
[
  {
    "partId": 102,
    "onHand": 3,
    "reserved": 0,
    "available": 3,
    "lastUpdated": "2024-01-15T10:00:00"
  },
  {
    "partId": 103,
    "onHand": 0,
    "reserved": 0,
    "available": 0,
    "lastUpdated": "2024-01-15T09:00:00"
  }
]
```

**Response (empty - no low stock):**
```json
[]
```

**Notes:**
- Returns same StockSummary structure as GET /api/parts
- Includes only parts where available < 5 (threshold)
- Always returns current state (not cached)

## Risk Analysis

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Low-stock API fails, indicators missing | Low | Medium | Error handling clears Set; fail-safe behavior |
| Frontend hardcodes threshold | Low | High | Frontend only reads backend response |
| Warning icon not supported | Low | Low | Unicode warning sign (⚠️) has wide support |
| Indicators don't update | Low | Medium | Explicit refresh after reservation |
| Threshold boundary error | Low | High | Comprehensive boundary tests |

## Success Criteria

- All 15 acceptance criteria from spec pass
- Backend tests verify threshold boundaries (4 included, 5 excluded, 6 excluded)
- Backend tests verify edge cases (zero, all low, none low, available vs onHand)
- Frontend tests verify indicator display and parallel loading
- Code review passes (Ship verdict)
- No regressions in existing functionality
