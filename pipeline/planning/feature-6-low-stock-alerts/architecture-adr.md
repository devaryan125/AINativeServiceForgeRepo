# Feature 6 — Low Stock Alerts for Critical Parts ADR

**Status:** Proposed (awaiting design approval)

**Related specification:** [Feature 6 — Low Stock Alerts for Critical Parts](../../features/feature-6-low-stock-alerts.md)

---

## Context

Feature 5 introduced low-stock warning indicators showing when parts fall below a threshold (available < 5). All low-stock parts are treated equally with amber warning icons. Dispatchers need to know which low-stock parts are critical (frequently used, high-priority, or required for emergency jobs) so they can prioritize restocking efforts before technicians arrive at job sites.

The system must classify parts as critical or non-critical, provide a filtered API endpoint for critical low-stock parts, and display a prominent badge showing the count of critical alerts. The parts list must visually distinguish critical low-stock (urgent, red icon) from non-critical low-stock (awareness, amber icon).

The system is an in-memory Spring Boot backend with Angular frontend. No database exists; state resets on restart. The Feature 5 LOW_STOCK_THRESHOLD constant (threshold = 5) and strict less-than logic (available < threshold) must be reused. Real-time WebSocket updates and user-configurable critical parts lists are explicitly out of scope.

---

## Decision

### Backend: Critical Parts Classification
- **Constant:** Define `private static final Set<Long> CRITICAL_PART_IDS = Set.of(101L, 103L);` in PartsReservationService
- **Service Method:** Add `getCriticalLowStock()` that filters `getAllStock()` to parts where `CRITICAL_PART_IDS.contains(partId) && available < LOW_STOCK_THRESHOLD`
- **Reuse Threshold:** Use existing `LOW_STOCK_THRESHOLD = 5` from Feature 5 (same constant, same < logic)

### Backend: Critical Low-Stock API Endpoint
- **Endpoint:** Add `GET /api/parts/critical-low-stock` to PartsReservationController
- **Response:** Return `ResponseEntity<List<StockSummary>>` with filtered list (empty array if no critical low-stock parts)
- **Shape Consistency:** Use same StockSummary DTO as existing GET /api/parts and GET /api/parts/low-stock endpoints

### Frontend: Critical Tracking and Badge
- **Service:** Add `criticalLowStock(): Observable<StockSummary[]>` to PartsReservationService calling new backend endpoint
- **State:** Add `criticalLowStockPartIds: Set<number>` and `criticalAlertCount: number` to component
- **Loading:** Extend existing forkJoin to three parallel calls: `allStock()`, `lowStock()`, `criticalLowStock()`
- **Badge:** Display count badge above parts table showing `criticalAlertCount`; hide badge when count = 0

### Frontend: Visual Distinction
- **Critical Low-Stock:** Red warning icon (#dc2626) for parts in `criticalLowStockPartIds` Set
- **Non-Critical Low-Stock:** Amber warning icon (#f59e0b, existing Feature 5 color) for parts in `lowStockPartIds` but not in `criticalLowStockPartIds`
- **Icon Logic:** Conditional: if `isCriticalLowStock(partId)` → red; else if `isLowStock(partId)` → amber; else no icon
- **Same Symbol:** Keep warning triangle emoji (⚠️) for both; only color changes

---

## Reason

### Why Hardcoded Constant for Critical Parts
The spec explicitly requires "backend constant list of critical part IDs" and excludes "user-configurable critical part lists" from scope. A Java Set.of() constant in the service layer is the simplest implementation matching these requirements. It keeps business logic (what is critical) in the service layer, not controller or data layer, following the same encapsulation pattern as LOW_STOCK_THRESHOLD from Feature 5.

Production systems would use a database table, configuration file, or admin UI to manage critical parts, but that is beyond the scope of this training boilerplate. The constant approach makes the classification clear and testable without introducing configuration infrastructure.

### Why Three API Endpoints (allStock, lowStock, criticalLowStock)
Creating a separate GET /api/parts/critical-low-stock endpoint follows the Feature 5 pattern of single-purpose RESTful endpoints. This keeps each endpoint simple and focused: GET /api/parts returns everything, GET /api/parts/low-stock filters to low stock, GET /api/parts/critical-low-stock filters to critical low stock.

The alternative of adding an `isCritical` boolean field to StockSummary would require modifying the existing DTO, which is a breaking change for Feature 5 consumers. It would also require all three endpoints to compute the critical flag, even when callers don't need it. The three-endpoint design avoids breaking changes and allows clients to request only the data they need.

The trade-off is fetching overlapping data (critical low-stock parts are a subset of low-stock parts, which are a subset of all parts). For this mock data training boilerplate with ~3 parts, the network overhead is negligible. The design prioritizes architectural cleanliness and backward compatibility over micro-optimization.

### Why Extend Existing forkJoin Pattern
Feature 5 established the pattern of parallel loading allStock and lowStock using RxJS forkJoin. Adding criticalLowStock as a third parallel call extends this pattern naturally without changing the architecture. All three API calls happen simultaneously, the component waits for all to complete, then updates state atomically. This minimizes total load time and keeps state consistent.

The alternative of sequential calls (load all, then filter locally) would require the frontend to duplicate the critical parts list, violating the principle that the backend is the single source of truth for business logic. The backend must own the critical classification so it can be tested, versioned, and changed without frontend redeployment.

### Why Red for Critical, Amber for Non-Critical
Red signals urgency and priority in universal UI design language (stop signs, error states, critical alerts). Amber/yellow signals caution and awareness (yield signs, warnings, non-critical alerts). This color distinction matches dispatcher mental models: critical parts need immediate attention and prioritized restocking; non-critical low stock is good to know but not urgent.

Using color instead of different icons (e.g., bell vs. triangle) makes the distinction faster to scan visually when viewing a list of many parts. The warning triangle shape is already familiar from Feature 5, so only the color change is needed to signal the new urgency level.

The design acknowledges color-blind accessibility concerns: aria-label and title attributes already provide screen reader support, both critical and non-critical use the same warning triangle shape (shape provides redundant encoding), and the badge count provides additional context. For production, additional visual distinctions (e.g., bold text, border, icon size) could be added, but color is sufficient for this training boilerplate.

### Why Badge Shows Count, Not List
The badge displays a simple count (e.g., "2") rather than listing specific part IDs or names. This design prioritizes simplicity and glanceability: dispatchers can immediately see the alert severity (0 = no action needed, 5 = many critical parts low) without reading details. The parts list below the badge provides the full details with red icons highlighting which specific parts are critical.

Clicking the badge could expand to a detailed alert list in a future feature, but that is out of scope. The count is sufficient for MVP dispatcher awareness, and the existing parts table provides all the information needed to act on the alerts.

---

## Impact

### Risk: Critical Parts Constant May Drift from Actual Inventory
If CRITICAL_PART_IDS contains part IDs that don't exist in MockDataStore, the endpoint silently returns fewer results. If new critical parts are added to seed data but not to the constant, they won't be tracked as critical.

**Mitigation:** Document the critical parts list in multiple places (service comment, Feature 6 decisions, MockDataStore seed data comments). Backend tests explicitly verify parts 101 and 103 exist and are critical. Acceptance test covers "critical part ID in constant but doesn't exist" edge case. For production, replace constant with database table or configuration file with validation ensuring all critical part IDs exist in inventory.

### Risk: Three API Calls Create Inconsistent Snapshots
If a reservation happens between the allStock, lowStock, and criticalLowStock calls during the forkJoin, the frontend may display inconsistent state (e.g., part 101 shows as low-stock in the table but badge count is stale).

**Mitigation:** Accept as known limitation (documented in Feature 5 Decision 7 - no backend synchronization for mock data). The component calls loadParts() after every successful reservation, automatically refreshing all three lists together and updating the badge. The inconsistency window is very small (milliseconds), and the next user action triggers a refresh. Manual "Refresh parts" button available for explicit updates.

For production with database: use a database transaction to ensure all three queries see the same snapshot, or implement backend caching with a single snapshot timestamp, or combine into a single endpoint returning `{ allParts, lowStockParts, criticalLowStockParts }` from one transaction.

### Risk: Modifying Warning Icon Logic May Break Feature 5
Adding conditional color logic to the existing warning indicator could inadvertently break non-critical low-stock display if the logic is incorrect or if the existing lowStockPartIds Set is modified.

**Mitigation:** Keep the existing `lowStockPartIds` Set unchanged (continues to track all low-stock parts as in Feature 5). Add a new `criticalLowStockPartIds` Set that tracks only critical low-stock parts. The icon logic becomes: if criticalLowStockPartIds.has(partId) → red; else if lowStockPartIds.has(partId) → amber; else no icon. This preserves Feature 5 behavior as a fallback when a part is not critical. Run Feature 5 regression tests to verify non-critical low-stock indicators still display correctly with amber color.

### Risk: Badge Count Becomes Stale After Reservation
If a reservation reduces a critical part below threshold, the badge won't update automatically without real-time push (which is out of scope).

**Mitigation:** The component already calls loadParts() after every successful reservation (Feature 5 pattern). This automatically refreshes allStock, lowStock, and criticalLowStock, updating the badge count. Explicit "Refresh parts" button available for manual refresh. Real-time WebSocket updates are explicitly out of scope per Feature 6 spec; polling or manual refresh is acceptable for training boilerplate.

### Trade-off Accepted: Hardcoded Critical Parts Requires Code Change to Modify
Dispatchers cannot add or remove critical parts at runtime. Changing the critical parts list requires modifying CRITICAL_PART_IDS in PartsReservationService.java, recompiling, and redeploying the backend.

**Impact:** Inflexible for production use. Acceptable for training boilerplate where the goal is demonstrating the feature functionality, not runtime configuration. Documented as known limitation. Production migration would replace the constant with a database table or configuration file with an admin UI for managing critical parts.

### Trade-off Accepted: Fetching Overlapping Data in Three API Calls
The criticalLowStock endpoint returns a subset of data already fetched by lowStock, which is itself a subset of allStock. This creates network and processing redundancy.

**Impact:** For 3 parts in mock data, the overhead is negligible (a few KB of JSON). For production with 1000+ parts, this could be optimized by adding an `isCritical` boolean to StockSummary and using a single endpoint, or by implementing backend caching to avoid redundant calculations. The current design prioritizes backward compatibility (doesn't modify existing endpoints/DTOs) and architectural simplicity (single-purpose endpoints) over performance optimization.

### Benefit: Extends Feature 5 Pattern Without Breaking Changes
The design cleanly extends the existing low-stock warning feature without modifying Feature 5 code or behavior. Feature 5's amber warning indicators continue to work for all low-stock parts; Feature 6 adds a red override for the critical subset. The forkJoin parallel loading pattern is reused. The StockSummary DTO shape is unchanged. This minimizes regression risk and makes Feature 6 easy to review and test independently.

---

**Approval Needed:** Human review and approval of this ADR before proceeding to implementation.
