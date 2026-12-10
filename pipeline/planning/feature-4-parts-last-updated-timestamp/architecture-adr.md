# Architecture Decision Record — Feature 4: Parts Last Updated Timestamp

**Status:** Approved  
**Date:** 2024-01-15  
**Decision makers:** Design Agent, pending Human Approval

## Context

Feature 4 adds "last updated" timestamp tracking to the parts inventory system. This is a pure display enhancement that extends Feature 2 (Parts Stock and Reservation). The system needs to track when each part's stock-related data was last modified and display this information to users in the parts inventory list.

The existing system uses MockDataStore for in-memory data storage, StockSummary DTO for API responses, and an Angular component for display. The implementation must integrate seamlessly with existing reservation logic without breaking current functionality.

## Decision

### 1. Timestamp Storage and Initialization

**Decision:** Store `lastUpdated` as a `LocalDateTime` field in the existing `PartInfo` record within `MockDataStore`.

**Rationale:**
- **Consistency:** Existing Job model uses `LocalDateTime` for scheduling timestamps. Using the same type maintains consistency.
- **Type safety:** Java's `LocalDateTime` provides type-safe date/time handling with built-in formatting support.
- **Simplicity:** PartInfo is already the internal representation for parts; adding a field here requires minimal structural changes.
- **Initialization point:** The `@PostConstruct` seed method is the natural place to initialize timestamps when parts are created.

**Alternatives considered:**
- **Separate timestamp map:** Would require additional data structure and synchronization. Rejected for added complexity.
- **String timestamp:** Would lose type safety and require manual parsing. Rejected for type safety concerns.
- **Instant or ZonedDateTime:** More complex than needed for local-time-only system. Rejected for simplicity.

**Implementation:**
```java
private record PartInfo(String sku, String name, LocalDateTime lastUpdated) {}
```

### 2. Timestamp Update Triggers

**Decision:** Update `lastUpdated` only on successful reservations (both single and batch) in the protected reservation methods.

**Rationale:**
- **State consistency:** Only state-changing operations should update timestamps. Failed reservations don't change state, so they shouldn't update timestamps.
- **Idempotency:** The existing idempotency mechanism (via key-based deduplication) ensures replayed requests don't duplicate timestamp updates.
- **Concurrency safety:** The existing `synchronized` blocks in `reserve()` and `reserveBatch()` already protect stock updates; timestamp updates happen within the same critical section.
- **Clear semantics:** "Last updated" means "when stock was last affected by a reservation," not "when stock was last queried."

**Update points:**
1. After successful reservation in `reserve()` method
2. After successful reservation in `reserveBatch()` method (for each affected part)
3. During initial seed in `@PostConstruct` method

**Non-update points:**
- Failed reservations (insufficient stock, invalid request)
- Idempotent replays (already recorded in acceptedReservations)
- Stock queries (read-only operations)

**Implementation pattern:**
```java
// After successful reservation
partInfo = new PartInfo(info.sku(), info.name(), LocalDateTime.now());
```

### 3. API Representation

**Decision:** Add `lastUpdated` field to `StockSummary` DTO; serialize as ISO 8601 string in JSON.

**Rationale:**
- **Standard format:** ISO 8601 is the industry standard for timestamp interchange. Format: `"2024-01-15T14:30:00"`.
- **Spring Boot default:** Spring Boot's Jackson configuration automatically serializes `LocalDateTime` to ISO 8601, requiring no custom serialization code.
- **Frontend compatibility:** JavaScript Date constructor and Angular DatePipe both parse ISO 8601 natively.
- **Minimal API change:** Adding a field to StockSummary is a backward-compatible change (clients ignore unknown fields).

**DTO update:**
```java
public class StockSummary {
    private Long partId;
    private int onHand;
    private int reserved;
    private int available;
    private LocalDateTime lastUpdated; // NEW FIELD
    // getters/setters
}
```

**JSON representation:**
```json
{
  "partId": 101,
  "onHand": 50,
  "reserved": 10,
  "available": 40,
  "lastUpdated": "2024-01-15T14:30:00"
}
```

**Alternatives considered:**
- **Unix timestamp (milliseconds):** Less human-readable; rejected for poor developer experience.
- **Formatted string from backend:** Tight coupling to UI format; rejected for separation of concerns.
- **Separate timestamp endpoint:** Unnecessary complexity; rejected for simplicity.

### 4. Frontend Display Format

**Decision:** Use Angular DatePipe to format timestamp as `"yyyy-MM-dd HH:mm"` (e.g., "2024-01-15 14:30") directly in the template.

**Rationale:**
- **Angular best practice:** DatePipe is the standard Angular way to format dates in templates.
- **Declarative:** Formatting in template is more declarative than programmatic formatting in component.
- **Testability:** DatePipe behavior is well-tested by Angular team; we only need to test that we pass correct data.
- **Performance:** DatePipe is optimized and memoized by Angular.
- **Localization-ready:** DatePipe respects locale settings if internationalization is added later.

**Template implementation:**
```html
<td>{{ part.lastUpdated | date:'yyyy-MM-dd HH:mm' }}</td>
```

**TypeScript model:**
```typescript
export interface StockSummary {
  partId: number;
  onHand: number;
  reserved: number;
  available: number;
  lastUpdated?: string; // Optional for graceful degradation
}
```

**Alternatives considered:**
- **Relative time ("5 minutes ago"):** More complex to implement and test; less precise. Rejected for simplicity.
- **Component method formatting:** More code, less declarative. Rejected for Angular best practices.
- **Moment.js or date-fns:** External dependency for simple formatting. Rejected for avoiding dependencies.

### 5. Null/Undefined Handling

**Decision:** Make `lastUpdated` optional in TypeScript interface; use Angular's safe navigation operator and default DatePipe behavior to show empty cell if missing.

**Rationale:**
- **Graceful degradation:** If backend doesn't provide timestamp (backward compatibility, error case), UI shouldn't break.
- **Angular safety:** Safe navigation operator (`part.lastUpdated | date`) returns empty string if lastUpdated is null/undefined.
- **User experience:** Empty cell is clearer than "Unknown" or "-" and doesn't clutter the display.
- **Backend guarantee:** Backend implementation ensures all parts have timestamps, but frontend defensiveness is good practice.

**Implementation:**
```html
<td>{{ part.lastUpdated | date:'yyyy-MM-dd HH:mm' }}</td>
```
If `lastUpdated` is null/undefined, the cell displays empty (DatePipe returns empty string for null input).

**Alternatives considered:**
- **Show "Unknown" or "-":** More explicit but adds visual noise. Rejected for cleaner UI.
- **Show placeholder icon:** Adds complexity. Rejected for simplicity.
- **Throw error on missing timestamp:** Too strict; breaks graceful degradation. Rejected.

### 6. Table Column Placement

**Decision:** Add "Last Updated" column after the "Available" column and before any action buttons.

**Rationale:**
- **Logical flow:** Users read left-to-right: Part ID → Stock levels → Last updated → Actions.
- **Stock context:** Placing timestamp near stock numbers provides context (when these numbers were last changed).
- **Non-critical information:** Timestamp is informational, not actionable, so it shouldn't precede action buttons.

**Table structure:**
```
| Part ID | On Hand | Reserved | Available | Last Updated | Actions |
```

**Alternatives considered:**
- **First column:** Too prominent for non-critical info. Rejected.
- **Last column (after actions):** Harder to associate with stock data. Rejected.

### 7. Concurrency and Thread Safety

**Decision:** Leverage existing synchronization in `MockDataStore` reservation methods; no additional locking needed.

**Rationale:**
- **Existing protection:** The `reserve()` and `reserveBatch()` methods already use `synchronized` blocks to protect stock updates.
- **Atomic update:** Timestamp update happens within the same critical section as stock update, ensuring consistency.
- **No new race conditions:** Since timestamp update is part of the already-protected reservation operation, no new concurrency issues are introduced.
- **Performance:** No additional synchronization overhead.

**Code pattern:**
```java
synchronized (acceptedReservations) {
    // Check stock, create reservation
    // Update stock counts
    // Update timestamp ← NEW: within existing lock
    partInfo = new PartInfo(info.sku(), info.name(), LocalDateTime.now());
}
```

**Alternatives considered:**
- **Separate timestamp lock:** Would introduce deadlock risk. Rejected.
- **Lock-free timestamp update:** Would allow timestamp/stock inconsistency. Rejected.

### 8. Testing Strategy

**Decision:** Add timestamp-specific test cases to existing test suites; verify behavior, not exact timestamp values.

**Rationale:**
- **Reuse infrastructure:** Existing `PartsReservationAcceptanceTest` already tests reservation flow; add timestamp assertions to same tests.
- **Behavior verification:** Test that timestamps exist, update correctly, and don't update incorrectly (failed reservations).
- **Timing tolerance:** Don't assert exact timestamp values; use "is recent" or "is updated" checks to avoid flaky tests.
- **Format verification:** Verify ISO 8601 format in API responses.

**Test categories:**
1. **Initialization tests:** Verify timestamps present after seed
2. **Update tests:** Verify timestamps change on successful reservation
3. **Non-update tests:** Verify timestamps don't change on failed reservation or idempotent retry
4. **API tests:** Verify timestamps in JSON responses
5. **UI tests:** Verify timestamp display and formatting

**Alternatives considered:**
- **Exact timestamp matching:** Too brittle (timing-dependent). Rejected.
- **Separate timestamp test suite:** Unnecessary separation. Rejected.

## Consequences

### Positive

- **Minimal code changes:** Extends existing structures without major refactoring
- **Type safety:** `LocalDateTime` provides compile-time safety
- **Standard formats:** ISO 8601 (API) and DatePipe (UI) are industry standards
- **Thread-safe:** Leverages existing synchronization, no new race conditions
- **Backward compatible:** Optional field in frontend handles missing data gracefully
- **Testable:** Clear behavior contracts make testing straightforward

### Negative

- **Timestamp reset on restart:** MockDataStore limitation means timestamps reset when application restarts. **Acceptable** for training project; would need persistent storage in production.
- **No historical tracking:** Only "last updated" is tracked, not full audit trail. **Acceptable** per spec (out of scope).
- **No timezone handling:** Uses server local time only. **Acceptable** per spec (consistent with existing Job timestamps).
- **Relative time not supported:** No "5 minutes ago" display. **Acceptable** per design decision (simpler implementation).

### Risks and Mitigations

| Risk | Mitigation |
|---|---|
| **Null timestamp breaks UI** | Optional field in TypeScript; DatePipe handles null gracefully |
| **Format inconsistency** | Use standard ISO 8601; test format in acceptance tests |
| **Idempotent replay updates timestamp** | Existing idempotency mechanism prevents this; add test to verify |
| **Concurrent updates conflict** | Existing synchronization protects updates; no new code needed |
| **Performance degradation** | LocalDateTime is lightweight; negligible impact |

## Implementation Notes

### File Changes Summary

| File | Change Type | Description |
|---|---|---|
| `MockDataStore.java` | Modify | Add lastUpdated to PartInfo; initialize on seed; update on reservation |
| `StockSummary.java` | Modify | Add lastUpdated field |
| `reservation.model.ts` | Modify | Add optional lastUpdated to StockSummary interface |
| `parts-reservation.component.html` | Modify | Add "Last Updated" column with DatePipe formatting |
| `PartsReservationAcceptanceTest.java` | Modify | Add timestamp verification tests |
| `parts-reservation.component.spec.ts` | Modify | Add timestamp display tests |

### Key Implementation Steps

1. **Backend (MockDataStore):**
   - Update PartInfo record constructor to include `LocalDateTime lastUpdated`
   - Initialize lastUpdated = `LocalDateTime.now()` in seed method for all parts
   - Add `LocalDateTime.now()` to PartInfo update in `reserve()` after successful reservation
   - Add `LocalDateTime.now()` to PartInfo updates in `reserveBatch()` after successful batch reservation
   - Add getter method: `public LocalDateTime getPartLastUpdated(Long partId)`

2. **Backend (StockSummary):**
   - Add `private LocalDateTime lastUpdated;` field
   - Add getter/setter
   - Update `getStock()` and `getAllStock()` to populate lastUpdated from PartInfo

3. **Frontend (TypeScript):**
   - Add `lastUpdated?: string;` to StockSummary interface

4. **Frontend (HTML):**
   - Add table header: `<th>Last Updated</th>`
   - Add table cell: `<td>{{ part.lastUpdated | date:'yyyy-MM-dd HH:mm' }}</td>`

5. **Tests:**
   - Add backend tests for timestamp initialization, updates, and non-updates
   - Add frontend tests for timestamp display and formatting

## Approval Status

**Design Stage:** Awaiting human approval

**Next Steps:** 
1. Human reviews and approves this design
2. Developer implements according to this plan
3. Tester verifies all acceptance criteria
4. Reviewer performs final code review

---

**Traceability:**
- **Spec:** [feature-4-parts-last-updated-timestamp.md](../../features/feature-4-parts-last-updated-timestamp.md)
- **Implementation Plan:** [implementation-plan.md](./implementation-plan.md)
- **Rules:** [no-over-reservation.md](../../rules/no-over-reservation.md) (not modified, but reservation update logic must respect it)
