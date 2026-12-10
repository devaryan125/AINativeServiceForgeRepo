# Feature 3 — Low-Stock Parts Query

| Field | Value |
|---|---|
| **Status** | Spec approved — ready for design |
| **One-line intent** | Let a dispatcher list parts whose available quantity is below a threshold they supply, as a read-only backend endpoint |
| **Depends on** | Feature 2 — parts stock and reservation model (requires `available` calculation) |
| **In scope** | A single read-only backend `GET` endpoint that accepts a threshold query parameter and returns parts filtered by available quantity below that threshold, using the existing stock calculation |
| **Out of scope** | Alerting, notifications, or push-based low-stock warnings; persisting thresholds or user preferences; dashboard UI; filtering by part attributes beyond stock; multi-threshold queries; historical trends or predictions |
| **Definition of Done** | The endpoint returns all parts whose `available` quantity is strictly less than the supplied threshold; the response uses the same stock summary shape as `GET /api/parts`; invalid thresholds return appropriate error responses; the endpoint does not modify inventory state |

## Overview

Dispatchers need visibility into which parts are running low to plan restocking or adjust job assignments. This feature adds a filtered query endpoint that accepts a numerical threshold and returns only the parts with available stock below that level. It reuses the existing in-memory stock calculation from Feature 2 and returns the same `StockSummary` DTO.

## In scope

- A `GET` endpoint at `/api/parts/low-stock` that accepts a mandatory `threshold` query parameter (positive whole number).
- Filter logic that compares each part's `available` quantity (on-hand minus reserved) to the supplied threshold.
- Return parts where `available < threshold` in ascending order by part ID.
- Use the existing `MockDataStore.getAllStock()` and `StockSummary` DTO; no new data structures or persistence.
- Return `400` for missing, negative, zero, or non-numeric thresholds with an `ApiError` message.
- Empty result list when no parts match the threshold (not an error).

## Out of scope

- Real-time push notifications or alerts when parts drop below threshold.
- Storing user-defined threshold preferences or per-part minimum levels.
- Angular UI for low-stock dashboard or reporting.
- Filtering by part metadata (SKU, name, category) beyond stock quantity.
- Multiple threshold parameters or ranges (e.g., "below 5 OR above 100").
- Historical stock levels, trends, or predictive analytics.
- Modifying inventory or reservations through this endpoint.
- MCP server interface for low-stock queries.

## Functional Requirements

1. **Endpoint contract:** The system shall expose `GET /api/parts/low-stock?threshold={value}` as a read-only endpoint.
2. **Mandatory threshold:** The `threshold` query parameter is required and must be a positive whole number (integer ≥ 1).
3. **Filtering logic:** The endpoint shall return all parts where `available < threshold`, where `available = onHand - reserved`.
4. **Response format:** The response shall be a JSON array of `StockSummary` objects, each containing `partId`, `onHand`, `reserved`, and `available` fields, identical to `GET /api/parts`.
5. **Ordering:** Results shall be sorted in ascending order by `partId` for consistency.
6. **Empty result:** When no parts match the threshold, return an empty array `[]` with HTTP status `200`.
7. **Invalid threshold - missing:** A request without the `threshold` parameter shall return `400` with an `ApiError` body.
8. **Invalid threshold - non-positive:** A threshold of zero, negative value, or non-integer shall return `400` with an `ApiError` body.
9. **Invalid threshold - non-numeric:** A threshold that cannot be parsed as an integer shall return `400` with an `ApiError` body.
10. **Stock calculation consistency:** The endpoint shall use the same atomic stock calculation as `GET /api/parts` and `GET /api/parts/{id}/stock` from Feature 2.
11. **Read-only operation:** The endpoint shall not modify `partStock`, `acceptedReservations`, or any other state in `MockDataStore`.
12. **Standard error format:** All error responses shall use the existing `ApiError` DTO: `{ "message": "..." }`.

## Use Cases

### UC-1: Dispatcher checks parts below threshold 5

**Given:** Parts with available quantities: 101 → 7, 102 → 3, 103 → 0  
**When:** Dispatcher calls `GET /api/parts/low-stock?threshold=5`  
**Then:** Response includes parts 102 and 103 (available < 5), excludes part 101

### UC-2: High threshold returns all parts

**Given:** Parts with available quantities: 101 → 7, 102 → 3, 103 → 0  
**When:** Dispatcher calls `GET /api/parts/low-stock?threshold=100`  
**Then:** Response includes all three parts (all have available < 100)

### UC-3: Low threshold returns subset

**Given:** Parts with available quantities: 101 → 7, 102 → 3, 103 → 0  
**When:** Dispatcher calls `GET /api/parts/low-stock?threshold=1`  
**Then:** Response includes only part 103 (available = 0 < 1)

### UC-4: No parts below threshold

**Given:** Parts with available quantities: 101 → 7, 102 → 3, 103 → 0  
**When:** Dispatcher calls `GET /api/parts/low-stock?threshold=0` (after validation fix: `threshold=1` minimum)  
**Then:** Response is empty array `[]` with status `200`

### UC-5: Missing threshold parameter

**Given:** Valid backend state  
**When:** Dispatcher calls `GET /api/parts/low-stock` (no query parameter)  
**Then:** Response is `400` with `ApiError`: "Threshold parameter is required"

### UC-6: Invalid threshold value

**Given:** Valid backend state  
**When:** Dispatcher calls `GET /api/parts/low-stock?threshold=abc`  
**Then:** Response is `400` with `ApiError`: "Threshold must be a positive integer"

## Acceptance Criteria

1. **UC-1 — Below threshold 5:** Given parts 101/7, 102/3, 103/0 available, when threshold is 5, response contains parts 102 and 103 only, in ascending ID order.
2. **UC-2 — High threshold:** Given parts 101/7, 102/3, 103/0 available, when threshold is 100, response contains all three parts in ascending ID order.
3. **UC-3 — Threshold 1:** Given parts 101/7, 102/3, 103/0 available, when threshold is 1, response contains only part 103.
4. **Empty result:** Given parts 101/10, 102/10, 103/10 available, when threshold is 1, response is empty array `[]` with status `200`.
5. **Stock calculation consistency:** The `available` values returned match those from `GET /api/parts` for the same instant (within synchronized access).
6. **Response format:** Each item in the response array has `partId`, `onHand`, `reserved`, and `available` fields matching `StockSummary`.
7. **Missing threshold:** A request to `/api/parts/low-stock` without the `threshold` parameter returns `400` and an `ApiError` body.
8. **Zero threshold:** A request with `threshold=0` returns `400` and an `ApiError` message stating threshold must be positive.
9. **Negative threshold:** A request with `threshold=-5` returns `400` and an `ApiError` message.
10. **Non-integer threshold:** A request with `threshold=3.5` returns `400` and an `ApiError` message.
11. **Non-numeric threshold:** A request with `threshold=abc` returns `400` and an `ApiError` message.
12. **Read-only guarantee:** Calling the endpoint multiple times with the same threshold does not change inventory, reservations, or accepted idempotency keys.
13. **Ordering:** Results are always sorted by `partId` in ascending order, regardless of threshold value.
14. **Existing endpoints unaffected:** `GET /api/parts` and `GET /api/parts/{id}/stock` continue to work as specified in Feature 2.

## Edge Cases

| Scenario | Threshold | Expected Behavior |
|----------|-----------|-------------------|
| All parts at zero available | Any positive | Return all parts |
| All parts well-stocked | 1 | Return empty array |
| Threshold equals max available | Exact match | Parts with available < threshold (strict less-than) |
| Single part exists | Any | Return that part if available < threshold, else empty |
| Threshold = 1 | 1 | Return parts with available = 0 only |
| Missing query param | (none) | 400 error |
| Blank threshold | `?threshold=` | 400 error |
| Negative number | -10 | 400 error |
| Decimal number | 2.5 | 400 error |
| String value | "low" | 400 error |
| Very large threshold | 999999 | Return all parts (valid request) |

## Dependencies

- **Feature 2 decisions:** This feature uses Feature 2's `available = onHand - reserved` calculation. No Feature 1 decisions govern inventory.
- **MockDataStore:** Reuses existing `getAllStock()` method and `StockSummary` DTO.
- **Atomic stock calculation:** The synchronized `getStock(partId)` method from Feature 2 ensures consistency.
- **ApiError DTO:** Existing error response format from Feature 2.

## Metrics and Verification Targets

- **Filtering accuracy:** Returned parts where `available >= threshold` divided by all returned parts. **Target:** 0% (zero false positives).
- **False negatives:** Parts with `available < threshold` not included in response, divided by all matching parts. **Target:** 0%.
- **Response consistency:** Calls to `/api/parts/low-stock?threshold=X` where returned `available` values don't match concurrent `GET /api/parts` for the same parts. **Target:** 0%.
- **Invalid threshold rejection rate:** Requests with invalid threshold that return `200` instead of `400`. **Target:** 0%.
- **State mutation rate:** Calls to this endpoint that modify inventory or reservations. **Target:** 0%.
- **Acceptance criteria pass rate:** Passing acceptance criteria divided by all criteria. **Target:** 100% before feature completion.

These are correctness metrics for tests and acceptance review; they do not require new telemetry infrastructure.

## Error Behavior

| Error Condition | HTTP Status | Response Body |
|----------------|-------------|---------------|
| Missing `threshold` parameter | 400 | `{ "message": "Threshold parameter is required" }` |
| Threshold = 0 | 400 | `{ "message": "Threshold must be a positive integer" }` |
| Threshold < 0 | 400 | `{ "message": "Threshold must be a positive integer" }` |
| Threshold is non-integer | 400 | `{ "message": "Threshold must be a positive integer" }` |
| Threshold is non-numeric | 400 | `{ "message": "Threshold must be a positive integer" }` |
| No parts match threshold | 200 | `[]` (empty array, not an error) |

## Artifacts This Feature Touches

- **New files:**
  - `backend/src/main/java/com/serviceforge/controller/LowStockController.java` or add method to `PartsReservationController`
  - `backend/src/test/java/com/serviceforge/controller/LowStockControllerTest.java` or extend existing test
  - `pipeline/features/feature-3-low-stock-parts-query.md` (this file)
  - `pipeline/decisions/feature-3-decisions.md` (if any implementation decisions need to be recorded)

- **Modified files:**
  - `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` - add `getLowStockParts(int threshold)` method
  - Possibly `backend/src/main/java/com/serviceforge/data/MockDataStore.java` - add filtering helper if needed (though `getAllStock()` + filter may suffice)

- **No changes to:**
  - Frontend (Angular) - out of scope for this feature
  - MCP server - out of scope
  - Existing `/api/parts` endpoints - remain unchanged
  - Feature 1 or Feature 2 logic - no dependencies

## Success Criteria Summary

**Feature is complete when:**
1. ✅ `GET /api/parts/low-stock?threshold={n}` returns parts with `available < n`
2. ✅ Invalid thresholds return `400` with appropriate error messages
3. ✅ Response format matches existing `StockSummary` DTO
4. ✅ Results are sorted by `partId` ascending
5. ✅ Endpoint is read-only (no state changes)
6. ✅ All 14 acceptance criteria pass
7. ✅ Backend tests cover valid queries, edge cases, and error conditions
8. ✅ Existing Feature 2 endpoints remain unaffected

---

**Specification Status:** ✅ Ready for human approval before proceeding to Design stage
