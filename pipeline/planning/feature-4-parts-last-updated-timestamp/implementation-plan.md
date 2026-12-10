# Feature 4 — Implementation Plan

**Status:** Design approved, ready for implementation

**Feature:** Display last updated timestamp for each part in the parts inventory list

**Dependencies:** Feature 2 (Parts Stock and Reservation) - extends existing parts inventory display

## Task Breakdown

| ID / Task | Owner | Depends on | Output | Estimate | Done check |
|---|---|---|---|---|---|
| T-01 / Add timestamp tracking to MockDataStore | Developer | None | PartInfo includes lastUpdated; timestamp initialized on seed; updated on reservation | 1–2 hours | All parts have valid lastUpdated; timestamps update on stock changes; test coverage verifies behavior |
| T-02 / Update StockSummary DTO | Developer | T-01 | StockSummary includes lastUpdated field; API returns timestamps | 0.5–1 hour | GET /api/parts and GET /api/parts/{id}/stock include lastUpdated in JSON response |
| T-03 / Update frontend model and component | Developer | T-02 | Frontend displays lastUpdated in parts table with formatted output | 1–2 hours | Parts table shows "Last Updated" column; timestamps formatted as "yyyy-MM-dd HH:mm"; null handling works |
| T-04 / Backend acceptance tests | Tester | T-01, T-02 | Tests verify timestamp initialization, updates, and API response | 1–2 hours | Tests pass for seed initialization, reservation updates, batch updates, failed reservation (no update), API response format |
| T-05 / Frontend component tests | Tester | T-03 | Tests verify timestamp display, formatting, and null handling | 1–2 hours | Tests pass for timestamp display, format conversion, table rendering, null/undefined handling |
| T-06 / Review and approve | Reviewer | T-04, T-05 | Review report with Ship/No-Ship verdict | 0.5–1 hour | All acceptance criteria met; code quality acceptable; tests comprehensive |

**Total estimated effort:** 6–10 hours

## Implementation Details

### Task T-01: Add Timestamp Tracking to MockDataStore

**Changes required:**

1. **Update PartInfo record:**
   - Add `LocalDateTime lastUpdated` field to PartInfo record
   - Update constructor to accept lastUpdated parameter
   - Initialize with current timestamp when parts are seeded in `@PostConstruct` method

2. **Track timestamp updates:**
   - Update lastUpdated in `reserve()` method after successful reservation
   - Update lastUpdated in `reserveBatch()` method for each affected part
   - Do NOT update timestamp if reservation fails (insufficient stock, invalid request)
   - Ensure idempotent retry does not update timestamp again

3. **Add getter method:**
   - Add `public LocalDateTime getPartLastUpdated(Long partId)` method
   - Returns lastUpdated for specified part
   - Throws NoSuchElementException if part not found

**Files modified:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java`

**Key decisions:**
- Use existing `LocalDateTime` type (consistent with Job timestamps)
- Initialize on seed (all parts start with valid timestamp)
- Update on successful reservation only (failed requests don't modify state)
- Thread-safe: existing synchronization in reserve methods protects timestamp updates

### Task T-02: Update StockSummary DTO

**Changes required:**

1. **Add field to StockSummary:**
   - Add `private LocalDateTime lastUpdated;` field
   - Add getter/setter or update constructor if using records
   - Ensure JSON serialization works (Spring Boot handles LocalDateTime automatically)

2. **Update MockDataStore methods:**
   - Modify `getStock(Long partId)` to include lastUpdated in returned StockSummary
   - Modify `getAllStock()` to include lastUpdated for each part

3. **Verify API responses:**
   - Ensure GET /api/parts returns lastUpdated in JSON
   - Ensure GET /api/parts/{id}/stock returns lastUpdated in JSON
   - Timestamp format in JSON: ISO 8601 (e.g., "2024-01-15T14:30:00")

**Files modified:**
- `backend/src/main/java/com/serviceforge/dto/StockSummary.java`
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` (getStock methods)

**Key decisions:**
- Use LocalDateTime (not String) in Java - Spring Boot handles JSON serialization
- ISO 8601 format in JSON for frontend parsing
- No timezone conversion (server local time, consistent with existing behavior)

### Task T-03: Update Frontend Model and Component

**Changes required:**

1. **Update TypeScript model:**
   - Add `lastUpdated?: string;` to StockSummary interface in `reservation.model.ts`
   - Optional field (handles gracefully if backend doesn't provide it)

2. **Update component logic:**
   - Add method to format timestamp: `formatTimestamp(timestamp: string): string`
   - Format: "yyyy-MM-dd HH:mm" (e.g., "2024-01-15 14:30")
   - Handle null/undefined: return "Unknown" or "-"
   - Use Angular DatePipe or manual formatting

3. **Update template:**
   - Add "Last Updated" column to parts table
   - Display formatted timestamp for each part
   - Apply appropriate CSS classes

4. **Update styles (optional):**
   - Add styling for timestamp column if needed
   - Ensure column width accommodates formatted timestamp

**Files modified:**
- `frontend/src/app/models/reservation.model.ts`
- `frontend/src/app/parts-reservation/parts-reservation.component.ts`
- `frontend/src/app/parts-reservation/parts-reservation.component.html`
- `frontend/src/app/parts-reservation/parts-reservation.component.css` (optional)

**Key decisions:**
- Use Angular DatePipe for formatting: `{{ part.lastUpdated | date:'yyyy-MM-dd HH:mm' }}`
- Handle missing timestamp gracefully (show "-" if null/undefined)
- Column placement: after existing status columns, before action buttons

### Task T-04: Backend Acceptance Tests

**Test cases to implement:**

1. **Test: Timestamps initialized on seed**
   - Verify all parts have non-null lastUpdated after application starts
   - Verify timestamps are recent (within last minute of test execution)

2. **Test: Timestamp updated on successful reservation**
   - Create reservation for Part 101
   - Verify Part 101's lastUpdated is updated
   - Verify timestamp is after reservation creation time

3. **Test: Other parts unchanged**
   - Create reservation for Part 101
   - Verify Part 102's lastUpdated remains unchanged

4. **Test: Batch reservation updates all affected parts**
   - Create batch reservation for Parts 101 and 102
   - Verify both parts' lastUpdated timestamps are updated
   - Verify timestamps are equal or very close (same reservation operation)

5. **Test: Failed reservation doesn't update timestamp**
   - Record Part 101's current lastUpdated
   - Attempt reservation with insufficient stock
   - Verify Part 101's lastUpdated remains unchanged

6. **Test: Idempotent retry doesn't update timestamp**
   - Create reservation with idempotency key
   - Record Part 101's lastUpdated
   - Retry same reservation with same key
   - Verify timestamp unchanged (idempotent replay)

7. **Test: API includes lastUpdated**
   - Call GET /api/parts
   - Verify response includes lastUpdated for each part
   - Verify timestamp format is ISO 8601

8. **Test: Single part API includes lastUpdated**
   - Call GET /api/parts/101/stock
   - Verify response includes lastUpdated
   - Verify timestamp format is ISO 8601

**Files modified:**
- `backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java`

**Key decisions:**
- Use existing test infrastructure (MockMvc, existing fixtures)
- Test timestamp behavior, not exact values (allow small time differences)
- Verify ISO 8601 format in JSON responses

### Task T-05: Frontend Component Tests

**Test cases to implement:**

1. **Test: Component receives and stores lastUpdated**
   - Mock service to return parts with lastUpdated
   - Verify component stores lastUpdated values

2. **Test: Timestamp formatting works**
   - Test formatTimestamp method with valid ISO 8601 input
   - Verify output matches "yyyy-MM-dd HH:mm" format

3. **Test: Null timestamp handling**
   - Test formatTimestamp with null input
   - Verify returns "Unknown" or "-"

4. **Test: Undefined timestamp handling**
   - Test formatTimestamp with undefined input
   - Verify returns "Unknown" or "-"

5. **Test: Table displays lastUpdated column**
   - Render component with mock parts data
   - Verify table includes "Last Updated" column header
   - Verify each row displays formatted timestamp

6. **Test: Timestamp updates after reservation**
   - Mock initial parts list with timestamps
   - Simulate successful reservation
   - Mock updated parts list with new timestamp
   - Verify UI updates to show new timestamp

**Files modified:**
- `frontend/src/app/parts-reservation/parts-reservation.component.spec.ts`

**Key decisions:**
- Use Angular TestBed for component tests
- Mock PartsReservationService responses
- Test DatePipe formatting behavior
- Verify DOM rendering of timestamp column

## Architecture Decision Record

See [architecture-adr.md](./architecture-adr.md) for detailed architectural decisions.

## Risk Analysis

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Timestamp format inconsistency between backend and frontend | Low | Medium | Use standard ISO 8601 in API; test format parsing |
| Null timestamp breaks UI | Low | High | Add null checks; handle gracefully with placeholder text |
| Concurrent updates create timestamp conflicts | Low | Low | Existing synchronization in MockDataStore protects updates |
| Idempotent retry incorrectly updates timestamp | Low | Medium | Test idempotent behavior; ensure timestamp only updates on new reservation |
| Performance impact of tracking timestamps | Very Low | Low | LocalDateTime is lightweight; no database involved |
| Timestamp reset on application restart | Expected | Low | Documented limitation of MockDataStore; acceptable for training project |

## Open Questions

None - design is complete and ready for implementation.

## Success Criteria

- All 10 acceptance criteria from spec pass
- Backend tests verify timestamp initialization and updates
- Frontend tests verify timestamp display and formatting
- Code review passes (Ship verdict)
- No regressions in existing parts reservation functionality
