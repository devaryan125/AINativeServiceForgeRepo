# Feature 4 — Parts Last Updated Timestamp Display

## Overview

- **Status:** Planned
- **Intent:** Display the last updated timestamp for each part in the parts inventory list
- **Depends on:** Feature 2 (Parts Stock and Reservation) - extends the parts inventory display
- **Policy revision:** None - this is a pure display enhancement

## In scope

- Add `lastUpdated` timestamp field to part data model (backend)
- Track when each part's stock is modified (seed, reservation, any future stock adjustment)
- Expose `lastUpdated` timestamp in the StockSummary API response
- Update frontend parts reservation component to display the timestamp for each part
- Format timestamp in human-readable format (e.g., "2024-01-15 10:30 AM" or relative time like "5 minutes ago")
- Initialize lastUpdated timestamps when parts are seeded in MockDataStore
- Update lastUpdated when reservations change stock levels

## Out of scope

- Tracking individual reservation timestamps (only part-level updates)
- Detailed audit trail or change history for parts
- Filtering or sorting by last updated timestamp
- Alerting or notifications based on stale inventory data
- Persisting timestamps across application restarts (MockDataStore limitation)
- Timezone handling (use server local time for consistency with existing timestamp handling)

## Definition of Done

- Backend PartInfo or stock tracking includes a lastUpdated field (LocalDateTime)
- lastUpdated is initialized when parts are seeded in MockDataStore
- lastUpdated is updated when any reservation changes stock levels
- StockSummary DTO includes lastUpdated field
- GET /parts endpoint returns lastUpdated for each part
- Frontend StockSummary model includes lastUpdated field
- Parts inventory table displays lastUpdated column with formatted timestamp
- Timestamp is formatted in readable format ("yyyy-MM-dd HH:mm" or similar)
- Refreshing parts list updates displayed timestamps
- Acceptance tests verify lastUpdated is set on seed and updated on reservation
- Frontend tests verify timestamp display and formatting

## Artifacts this feature touches

- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` — add lastUpdated tracking
- `backend/src/main/java/com/serviceforge/dto/StockSummary.java` — add lastUpdated field
- `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java` — ensure endpoint returns timestamps
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` — update lastUpdated on reservations
- `frontend/src/app/models/reservation.model.ts` — add lastUpdated to StockSummary interface
- `frontend/src/app/parts-reservation/parts-reservation.component.ts` — handle timestamp display
- `frontend/src/app/parts-reservation/parts-reservation.component.html` — add lastUpdated column to table
- `frontend/src/app/parts-reservation/parts-reservation.component.css` — optional styling for timestamp
- `backend/src/test/java/com/serviceforge/controller/PartsReservationAcceptanceTest.java` — verify timestamp behavior
- `frontend/src/app/parts-reservation/parts-reservation.component.spec.ts` — verify timestamp display

## Requirements detail

### Dependencies

- **Feature 2 (Parts Stock and Reservation):** This feature extends the existing parts inventory display. The StockSummary API and frontend component must exist.
- **Project constraints:** Use in-memory MockDataStore; timestamps reset on application restart.

### Definitions and assumptions

- **Last Updated:** The most recent time when a part's stock-related data changed (seed initialization, reservation creation).
- **Timestamp format:** ISO 8601 for backend storage and transmission; human-readable format for UI display.
- **Update triggers:** Part seed initialization, reservation creation (both single and batch).
- **Scope:** Part-level only; individual reservation timestamps are not tracked.
- Timestamps use server local time (consistent with existing Job timestamps).
- Timestamps are not persisted across application restarts (MockDataStore limitation).

### Functional requirements

1. The system shall store a lastUpdated timestamp (LocalDateTime) for each part.
2. The system shall initialize lastUpdated to the current time when parts are seeded in MockDataStore.
3. The system shall update lastUpdated to the current time when a reservation is created for that part.
4. The system shall include lastUpdated in the StockSummary response for GET /parts.
5. The system shall include lastUpdated in the StockSummary response for GET /parts/{id}.
6. The frontend shall display lastUpdated in the parts inventory table.
7. The frontend shall format lastUpdated in a human-readable format (e.g., "yyyy-MM-dd HH:mm").
8. Refreshing the parts list shall display current lastUpdated values.
9. After creating a reservation, the parts list refresh shall show updated timestamps for affected parts.

### Use cases

- **UC-1 — Initial display:** When the user loads the parts reservation page, each part shows when it was last modified.
- **UC-2 — After reservation:** After successfully reserving a part, the refreshed parts list shows the updated timestamp for that part.
- **UC-3 — Stale data identification:** Users can identify which parts haven't been modified recently by comparing timestamps.

### Acceptance criteria

1. **Seed initialization:** Given the application starts, when parts are seeded, each part has a lastUpdated timestamp set to the seed time.
2. **Reservation updates timestamp:** Given a successful reservation for Part 101, when the parts list is refreshed, Part 101's lastUpdated reflects the reservation time.
3. **Other parts unchanged:** Given a reservation for Part 101, when checking Part 102, its lastUpdated remains unchanged.
4. **API includes timestamp:** Given a request to GET /parts, the response includes lastUpdated for each part.
5. **UI displays timestamp:** Given the parts inventory table is loaded, each row shows the lastUpdated value in readable format.
6. **Format is readable:** Given a lastUpdated of 2024-01-15T14:30:00, the UI displays "2024-01-15 14:30" or similar readable format.
7. **Batch reservation updates:** Given a batch reservation for Parts 101 and 102, both parts' lastUpdated timestamps are updated.
8. **Failed reservation doesn't update:** Given a reservation fails (insufficient stock), the part's lastUpdated remains unchanged.
9. **Timestamp precision:** Timestamps include at least minute-level precision.
10. **Null safety:** Given a part somehow has no lastUpdated (should not happen), the UI handles it gracefully (shows "Unknown" or similar).

### Edge cases

- **Application restart:** All timestamps reset to seed time (MockDataStore limitation - acceptable).
- **Concurrent reservations:** Multiple reservations for the same part update lastUpdated to the most recent reservation time.
- **Failed reservation:** No timestamp update occurs.
- **Idempotent retry:** Replaying a successful reservation does not update lastUpdated again (timestamp remains from original reservation).
- **Null timestamp:** Should not occur if implemented correctly; frontend handles gracefully if it does.
- **Very old timestamp:** No special handling; displayed as-is.
- **Future timestamp:** Should not occur in normal operation; displayed as-is if it somehow happens.

### Metrics and verification targets

- **Timestamp initialization rate:** Parts with valid lastUpdated after seed. **Target:** 100%.
- **Timestamp update accuracy:** Reservations that correctly update lastUpdated. **Target:** 100%.
- **UI display rate:** Parts in UI with correctly formatted lastUpdated. **Target:** 100%.
- **Acceptance criteria pass rate:** Passing acceptance criteria divided by all criteria above. **Target:** 100% before feature completion.

### Error behavior

- **Missing timestamp in backend:** Should not occur if implemented correctly; backend initialization ensures all parts have timestamps.
- **Missing timestamp in frontend:** UI should display "Unknown" or "-" instead of breaking.
- **Invalid timestamp format:** Backend uses LocalDateTime; frontend displays as formatted string; parsing errors should not occur.
- **Null lastUpdated:** Frontend checks for null and displays placeholder text.

### UI/UX considerations

- **Column placement:** Add lastUpdated column after the "Status" column in the parts table.
- **Column header:** "Last Updated"
- **Format:** "yyyy-MM-dd HH:mm" (e.g., "2024-01-15 14:30")
- **Alignment:** Left-aligned text
- **Width:** Auto or ~150px to accommodate formatted timestamp
- **Alternative format option:** Could use relative time (e.g., "5 minutes ago") but fixed format is simpler and more precise.

### Testing strategy

- **Backend unit tests:** Verify timestamp initialization and updates in MockDataStore.
- **Backend acceptance tests:** Verify timestamp in API responses and correct updates on reservation.
- **Frontend unit tests:** Verify timestamp display, formatting, and null handling.
- **Frontend component tests:** Verify table displays lastUpdated column correctly.
- **Integration tests:** Verify end-to-end flow: seed → display → reserve → refresh → updated timestamp shown.
