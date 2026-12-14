# Feature 6 — Low Stock Alerts for Critical Parts

| Field | Value |
|---|---|
| **Status** | Candidate-built / in progress |
| **One-line intent** | Alert dispatchers when critical parts fall below threshold so they can prioritize restocking before technicians arrive at job sites |
| **Depends on** | Feature 5 Decision 1 (LOW_STOCK_THRESHOLD constant in PartsReservationService) — the threshold value and low-stock determination logic are reused for alert triggering |
| **In scope** | Classify parts as critical or non-critical using a backend constant list of critical part IDs; expose GET /api/parts/critical-low-stock endpoint returning only critical parts below threshold; display critical low-stock count badge in frontend header or dashboard; visual distinction between critical and non-critical low-stock indicators in parts list; refresh alert count when parts list is refreshed |
| **Out of scope** | Email or SMS notifications to users; push notifications; real-time WebSocket updates; user-configurable critical part lists; per-part thresholds; automatic reorder triggers; integration with procurement systems; alert history or audit log; snooze or acknowledge functionality; different thresholds for critical vs non-critical parts |
| **Definition of Done** | Critical parts list defined as backend constant (Set or List of part IDs)<br>GET /api/parts/critical-low-stock returns StockSummary list filtered to critical parts with available < threshold<br>Frontend displays count badge showing number of critical low-stock parts<br>Badge updates when parts list refreshes or reservation succeeds<br>Parts list visually distinguishes critical low-stock (red icon) from non-critical low-stock (amber icon)<br>Zero critical low-stock parts shows no badge or shows "0"<br>Tests verify critical parts filtering, boundary cases, and badge display |

## Acceptance criteria

1. **Critical parts list exists:** Given the backend is running, when PartsReservationService is inspected, a constant Set or List defines which part IDs are critical.
2. **Critical low-stock endpoint exists:** Given the backend is running, when GET /api/parts/critical-low-stock is requested, it returns 200 with a list of StockSummary objects.
3. **Critical filtering:** Given parts 101 (critical) and 102 (non-critical) both have available quantity 3 and threshold 5, when GET /api/parts/critical-low-stock is requested, only part 101 is included in the response.
4. **Non-critical excluded:** Given part 102 is non-critical with available quantity 2 and threshold 5, when GET /api/parts/critical-low-stock is requested, part 102 is NOT included.
5. **Critical but not low excluded:** Given part 101 is critical with available quantity 10 and threshold 5, when GET /api/parts/critical-low-stock is requested, part 101 is NOT included.
6. **Multiple critical low parts:** Given parts 101 and 103 are critical with available quantities 2 and 3, and part 102 is non-critical with available 1, and threshold 5, when GET /api/parts/critical-low-stock is requested, the response includes exactly parts 101 and 103.
7. **Empty critical list:** Given no critical parts exist, when GET /api/parts/critical-low-stock is requested, the response is an empty list.
8. **All critical parts adequate stock:** Given all critical parts have available >= threshold, when GET /api/parts/critical-low-stock is requested, the response is an empty list.
9. **Badge displays count:** Given 2 critical parts are low stock, when the frontend loads, the badge displays "2".
10. **Badge shows zero:** Given no critical parts are low stock, when the frontend loads, the badge displays "0" or is hidden.
11. **Badge updates on refresh:** Given the parts list is refreshed after a reservation reduces a critical part below threshold, when the badge is updated, it increments by 1.
12. **Visual distinction in list:** Given part 101 (critical, available 3) and part 102 (non-critical, available 2) are both below threshold 5, when the parts list displays, part 101 shows a red warning icon and part 102 shows an amber warning icon.
13. **Critical icon only for critical low parts:** Given part 101 is critical with available 10 (above threshold), when the parts list displays, part 101 has no warning icon.
14. **Response shape consistency:** Given GET /api/parts/critical-low-stock returns parts, the response uses the same StockSummary structure as GET /api/parts and GET /api/parts/low-stock.
15. **Threshold reuse:** Given LOW_STOCK_THRESHOLD is 5 in PartsReservationService, when determining critical low-stock status, available < 5 is used (same logic as Feature 5).

## Edge cases

| Case | Expected behavior |
|---|---|
| Part is critical but available equals threshold | Excluded from critical-low-stock list (uses same < logic as Feature 5) |
| Part is critical with available 0 | Included in critical-low-stock list; red icon displayed |
| All parts are critical | Critical-low-stock list equals general low-stock list filtered to threshold |
| No parts are critical | Critical-low-stock list always empty; badge shows 0 or hidden |
| Critical part ID in constant but part doesn't exist in inventory | Silently ignored; endpoint returns only existing parts |
| Part ID exists in inventory but not in critical list | Treated as non-critical; amber icon if low stock |
| Badge with count > 9 | Display actual number (e.g., "12"); no truncation needed for training boilerplate |
| Concurrent reservation changes critical part availability | Next refresh updates badge; no real-time push (documented out of scope) |
| Application restart | Critical parts list constant remains; stock resets to seed; badge reflects seed state |
| Frontend loads before critical-low-stock endpoint ready | Standard error handling; badge shows error state or 0 |

## Dependencies

- **Feature 5 Decision 1 (LOW_STOCK_THRESHOLD constant):** This feature reuses the same threshold value and < comparison logic defined in Feature 5. The critical-low-stock determination is: `isCritical(partId) && available < LOW_STOCK_THRESHOLD`.
- **Feature 5 (Low Stock Warning Indicator):** This feature extends the existing low-stock display by adding critical part classification. The GET /api/parts/low-stock endpoint and frontend low-stock indicator logic must exist.
- **Feature 2 (Parts Stock and Reservation):** The StockSummary DTO, PartsReservationService, and parts list UI must exist.
- **Project constraints:** Use in-memory MockDataStore; critical parts list is a Java constant (Set<Long> or List<Long>), not runtime-configurable or persisted.

## Metrics

| Metric | Definition / formula | Target | Verification source |
|---|---|---|---|
| Critical filtering accuracy | Critical-low-stock queries where only critical parts with available < threshold are returned | 100% | Backend acceptance tests with mixed critical/non-critical parts |
| Badge count accuracy | Badge count matches critical-low-stock endpoint response length | 100% | Frontend component tests comparing badge to API response |
| Icon distinction accuracy | Parts displayed with correct icon color (red for critical low, amber for non-critical low) | 100% | Frontend component tests with mock data |
| Acceptance criteria pass rate | Passing acceptance criteria divided by all criteria above | 100% before feature completion | Test execution and mapping |

These are feature correctness metrics for tests and acceptance review; they do not require a new telemetry or analytics system.

## Artifacts this feature touches

(Initially empty; later changed paths are recorded in the handoff record)
