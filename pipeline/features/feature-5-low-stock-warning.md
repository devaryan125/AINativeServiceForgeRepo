# Feature 5 — Low Stock Warning Indicator

| Field | Value |
|---|---|
| **Status** | Candidate-built / in progress |
| **One-line intent** | Display parts with quantity below a configurable threshold to alert users to low inventory |
| **Depends on** | Feature 2 (Parts Stock and Reservation) — the parts inventory API and display must exist; Feature 4 (Parts Last Updated Timestamp Display) — extends the parts list display |
| **In scope** | A new GET /api/parts/low-stock endpoint that returns parts where available quantity is below a configurable threshold; frontend UI warning indicator in the parts list showing which parts are low stock; threshold value configurable as a backend constant |
| **Out of scope** | User-configurable threshold (threshold is a backend constant, not runtime-configurable); automatic reordering or purchase orders; email or push notifications; filtering or sorting the main parts list by low-stock status; predictive low-stock alerts based on usage trends; threshold persistence across restarts; different thresholds for different part types |
| **Definition of Done** | GET /api/parts/low-stock returns parts where available quantity is below the threshold, using the same StockSummary shape as GET /api/parts<br>Threshold is defined as a named constant in the backend service<br>Parts with available quantity strictly less than threshold are included; parts with available equal to or above threshold are excluded<br>Frontend parts list displays a visual warning indicator (icon or badge) for parts in the low-stock list<br>Refreshing the parts list updates low-stock indicators based on current availability<br>Low-stock status is determined by available quantity, not on-hand quantity<br>Tests verify threshold boundary (threshold-1 included, threshold excluded), zero availability, all parts low, no parts low, and UI indicator display |

## Acceptance criteria

1. **Low-stock endpoint exists:** Given the backend is running, when GET /api/parts/low-stock is requested, it returns 200 with a list of StockSummary objects.
2. **Threshold boundary — below:** Given a part with available quantity 4 and threshold 5, when GET /api/parts/low-stock is requested, that part is included in the response.
3. **Threshold boundary — equal:** Given a part with available quantity 5 and threshold 5, when GET /api/parts/low-stock is requested, that part is NOT included in the response.
4. **Threshold boundary — above:** Given a part with available quantity 6 and threshold 5, when GET /api/parts/low-stock is requested, that part is NOT included in the response.
5. **Zero available stock:** Given a part with available quantity 0 and threshold 5, when GET /api/parts/low-stock is requested, that part is included in the response.
6. **Multiple low parts:** Given three parts with available quantities 2, 3, and 10, and threshold 5, when GET /api/parts/low-stock is requested, the response includes exactly the two parts with quantities 2 and 3.
7. **No low-stock parts:** Given all parts have available quantity at or above the threshold, when GET /api/parts/low-stock is requested, the response is an empty list.
8. **All parts low:** Given all parts have available quantity below the threshold, when GET /api/parts/low-stock is requested, all parts are included in the response.
9. **Available not on-hand:** Given a part with on-hand 10, reserved 7, available 3, and threshold 5, when GET /api/parts/low-stock is requested, that part is included because available (3) is below threshold, even though on-hand (10) is above threshold.
10. **Response shape:** Given GET /api/parts/low-stock returns parts, the response uses the same StockSummary structure as GET /api/parts, including partId, onHand, reserved, available, and lastUpdated fields.
11. **Frontend indicator display:** Given the frontend loads the parts list and identifies low-stock parts, when a part's available quantity is below threshold, a warning indicator is displayed next to that part in the list.
12. **Frontend indicator absence:** Given a part's available quantity is at or above threshold, when the parts list is displayed, no warning indicator is shown for that part.
13. **Frontend refresh updates indicators:** Given the parts list is displayed with low-stock indicators, when stock changes (via reservation) and the list is refreshed, the indicators update to reflect current low-stock status.
14. **Threshold as constant:** Given the threshold value is defined in the backend, when checking the PartsReservationService or related configuration, the threshold is a named constant (e.g., LOW_STOCK_THRESHOLD = 5), not a database value or runtime parameter.
15. **Endpoint returns current state:** Given reservations have changed stock, when GET /api/parts/low-stock is called, it returns parts based on current available quantities, not cached or stale data.

## Edge cases

| Case | Expected behavior |
|---|---|
| Zero on-hand and zero reserved (available = 0) | Part is included in low-stock list if threshold > 0 |
| Negative available (should not occur in normal operation) | If defensive checks allow, treat as low stock; ideal: prevent negative available |
| Threshold set to 0 | Only parts with negative available (impossible under normal rules) would match; typically returns empty list |
| Threshold set very high (e.g., 1000) | All parts with available < 1000 are included; valid configuration |
| Reserved equals on-hand (available = 0) | Part is included in low-stock list |
| Part available exactly at threshold after reservation | Part removed from low-stock list; indicator disappears on refresh |
| Part available drops below threshold after reservation | Part added to low-stock list; indicator appears on refresh |
| All parts have same available quantity below threshold | All parts returned in low-stock list |
| All parts have same available quantity at threshold | Empty low-stock list returned |
| Application restart | Threshold constant remains; stock resets to seed values; low-stock list reflects seed state |
| Concurrent reservation and low-stock query | Low-stock query uses current stock state; may or may not reflect in-progress reservation depending on timing |
| Frontend loads before backend ready | Standard error handling; retry or display error message |

## Dependencies

- **Feature 2 (Parts Stock and Reservation):** This feature extends the existing GET /api/parts endpoint and StockSummary DTO. The parts inventory data model (on-hand, reserved, available) must exist, and the PartsReservationService must expose stock information.
- **Feature 4 (Parts Last Updated Timestamp Display):** This feature builds on the parts list UI that already displays stock information and lastUpdated timestamps. The frontend parts-reservation component must exist.
- **Project constraints:** Use in-memory MockDataStore; threshold is a Java constant, not persisted configuration.

## Metrics

| Metric | Definition / formula | Target | Verification source |
|---|---|---|---|
| Threshold boundary accuracy | Low-stock queries where parts with available < threshold are included and parts with available >= threshold are excluded | 100% | Backend acceptance tests covering boundary cases |
| Available vs on-hand correctness | Low-stock determinations based on available quantity, not on-hand quantity | 100% | Test case with on-hand above threshold but available below threshold |
| UI indicator accuracy | Parts displayed with warning indicator that match the low-stock API response | 100% | Frontend component tests comparing API response to displayed indicators |
| Acceptance criteria pass rate | Passing acceptance criteria divided by all criteria above | 100% before feature completion | Test execution and mapping |

These are feature correctness metrics for tests and acceptance review; they do not require a new telemetry or analytics system.

## Artifacts this feature touches

(Initially empty; later changed paths are recorded in the handoff record)
