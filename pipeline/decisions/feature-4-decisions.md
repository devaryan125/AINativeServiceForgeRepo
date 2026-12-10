# Feature 4 — Decision Log

Decisions made while building Feature 4 (Parts Last Updated Timestamp Display) that later features may need to retrieve. This file exists so a later feature's memory-retrieval step has something concrete to pull from, rather than needing the entire build history in context.

## Decision: timestamp format is ISO 8601 in API, "yyyy-MM-dd HH:mm" in UI

**What was decided:** The backend stores timestamps as `LocalDateTime` and serializes to JSON in ISO 8601 format (`"2024-01-15T14:30:00"`). The frontend displays timestamps using Angular DatePipe with format `"yyyy-MM-dd HH:mm"` (e.g., "2024-01-15 14:30").

**Why it matters beyond Feature 4:** Any future feature that displays or processes part timestamps should follow this format convention. ISO 8601 ensures machine-parseable interchange; the UI format balances precision with readability.

**Where it lives in code:**
- Backend: `backend/src/main/java/com/serviceforge/dto/StockSummary.java` - `@JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss")` annotation
- Backend: `backend/src/main/resources/application.properties` - Jackson serialization config
- Frontend: `frontend/src/app/parts-reservation/parts-reservation.component.html` - DatePipe `{{ part.lastUpdated | date:'yyyy-MM-dd HH:mm' }}`

## Decision: timestamps update only on successful reservations, not on failures or idempotent replays

**What was decided:** A part's `lastUpdated` timestamp is updated only when a reservation successfully changes stock state. Failed reservations (insufficient stock, invalid job, critic rejection) do not update timestamps. Idempotent replays of already-accepted reservations do not update timestamps.

**Why it matters:** "Last updated" means "when stock was last affected by a reservation," not "when stock was last queried or attempted." This semantic is consistent with the state-change principle: only operations that mutate state update timestamps.

**Where it lives in code:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java`
- `reserve()`: Timestamp update occurs after `acceptedReservations.put(key, accepted)` within synchronized block
- `reserveBatch()`: Timestamp update for all affected parts after batch commit
- Idempotent check returns cached response before timestamp update code is reached

**Test verification:**
- `failedReservationDoesNotUpdateTimestamp` - verifies no update on insufficient stock
- `idempotentRetryDoesNotUpdateTimestamp` - verifies no update on replay

## Decision: batch reservations use same timestamp for all affected parts

**What was decided:** When a batch reservation affects multiple parts (e.g., Parts 101 and 102), all parts receive the same `lastUpdated` timestamp value. This is achieved by capturing `LocalDateTime.now()` once at the start of the timestamp-update loop and using that value for all parts.

**Why it matters:** Identical timestamps for parts in the same batch operation communicate that those parts were modified as part of a single atomic operation. Future features that reason about "which parts were updated together" can rely on timestamp equality as a signal.

**Where it lives in code:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` - `reserveBatch()` method
- Line: `LocalDateTime updateTime = LocalDateTime.now();` before loop
- Loop updates all staged parts with same `updateTime`

**Test verification:**
- `batchReservationUpdatesAllAffectedPartsTimestamps` - asserts `timestamp101After.equals(timestamp102After)`

## Decision: timestamps are stored in PartInfo record, not in a separate map

**What was decided:** The `lastUpdated` timestamp is stored as a field in the existing `PartInfo` record (`PartInfo(String sku, String name, LocalDateTime lastUpdated)`), not in a separate `Map<Long, LocalDateTime>`.

**Why it matters:** Keeping timestamp with part metadata ensures atomic updates (single `partInfo.put()` call) and simplifies retrieval (no cross-map lookups). This design choice maintains the existing PartInfo-as-single-source-of-truth pattern.

**Where it lives in code:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` - `private record PartInfo(String sku, String name, LocalDateTime lastUpdated)`
- Seed method initializes all three fields together
- Reservation methods update PartInfo with new timestamp

**Alternative considered:** Separate `Map<Long, LocalDateTime> partTimestamps` was rejected for added complexity and potential synchronization issues.

## Decision: use LocalDateTime for timestamps (not Instant or ZonedDateTime)

**What was decided:** Timestamps are represented as `java.time.LocalDateTime`, consistent with the existing `Job` model's use of LocalDateTime for `startTime` and `endTime`.

**Why it matters:** Consistency across the codebase reduces cognitive load and serialization complexity. LocalDateTime is sufficient for server-local timestamps in a training project without timezone distribution requirements.

**Where it lives in code:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` - PartInfo record, seed method, reservation methods
- `backend/src/main/java/com/serviceforge/dto/StockSummary.java` - DTO field type

**Alternative considered:** `Instant` or `ZonedDateTime` for UTC/timezone support. Rejected because spec explicitly excludes timezone handling, and consistency with existing Job timestamps is more important.

## Decision: frontend uses optional field for graceful degradation

**What was decided:** The TypeScript `StockSummary` interface declares `lastUpdated` as optional (`lastUpdated?: string;`). Angular's DatePipe returns an empty string for null/undefined input, so missing timestamps display as empty cells rather than causing errors.

**Why it matters:** Defensive frontend implementation allows the UI to function even if the backend doesn't provide timestamps (backward compatibility, partial rollout, error scenarios). This follows the graceful degradation principle.

**Where it lives in code:**
- `frontend/src/app/models/reservation.model.ts` - `lastUpdated?: string;` in StockSummary interface
- `frontend/src/app/parts-reservation/parts-reservation.component.html` - DatePipe handles null gracefully

**Test verification:**
- `handles missing lastUpdated gracefully` - tests undefined field
- `handles null lastUpdated gracefully` - tests explicit null value

## Decision: timestamp updates occur within existing synchronized blocks (no new locks)

**What was decided:** Timestamp updates are placed within the existing `synchronized (acceptedReservations)` blocks in `reserve()` and `reserveBatch()` methods. No new synchronization primitives are introduced.

**Why it matters:** Leveraging existing locks avoids deadlock risk and ensures timestamp updates are atomic with stock updates. Future concurrency changes should maintain this pattern: timestamp updates must be protected by the same lock that protects the reservation commit.

**Where it lives in code:**
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java`
- `reserve()`: Timestamp update at lines after `acceptedReservations.put()`
- `reserveBatch()`: Timestamp update loop after batch commit

**Rule preserved:** `pipeline/rules/no-over-reservation.md` - timestamp updates do not weaken atomic availability check and reservation write.

## Decision: Jackson date serialization configured globally in application.properties

**What was decided:** To ensure consistent ISO 8601 serialization of `LocalDateTime` fields, Jackson is configured globally in `application.properties`:
```properties
spring.jackson.serialization.write-dates-as-timestamps=false
spring.jackson.date-format=yyyy-MM-dd'T'HH:mm:ss
```

Additionally, `StockSummary` uses `@JsonFormat` annotation for explicit field-level control.

**Why it matters:** Global configuration ensures all LocalDateTime fields serialize consistently. Future DTOs with timestamp fields benefit from this configuration without per-field annotations (though field-level `@JsonFormat` is still recommended for explicitness).

**Where it lives in code:**
- `backend/src/main/resources/application.properties` - Jackson config
- `backend/src/main/java/com/serviceforge/dto/StockSummary.java` - `@JsonFormat` annotation (redundant with global config, but explicit)

## Decision: timestamps reset on application restart (MockDataStore limitation, acceptable)

**What was decided:** Timestamps are stored in-memory in `MockDataStore` and reset to seed time on application restart. This is an **accepted limitation** documented in the spec's "Out of scope" section.

**Why it matters:** This is intentional non-persistence for a training project. Future features should not assume timestamps survive restarts. If timestamp history becomes critical, a persistent storage layer would be needed (out of scope for Feature 4).

**Where documented:**
- `pipeline/features/feature-4-parts-last-updated-timestamp.md` - "Out of scope: Persisting timestamps across application restarts"
- `pipeline/planning/feature-4-parts-last-updated-timestamp/architecture-adr.md` - Consequences section

## Approval and Provenance

**Human approvals:**
- Spec approved: 2024-01-15 (Human: "Approve")
- Design approved: 2024-01-15 (Human: "Approve")
- Review verdict: SHIP (2024-01-15, Review Agent, `docs/reviews/feature-4-review.md`)

**Source revisions:**
- Spec: `pipeline/features/feature-4-parts-last-updated-timestamp.md` (uncommitted)
- Design: `pipeline/planning/feature-4-parts-last-updated-timestamp/implementation-plan.md` and `architecture-adr.md` (uncommitted)
- Review: `docs/reviews/feature-4-review.md` (uncommitted)

**Test evidence:**
- Backend: 27/27 tests passing (`PartsReservationAcceptanceTest.java`, Maven run 2024-12-11 01:25:11)
- Feature-specific: 8 new tests covering all backend acceptance criteria

**Memory write timestamp:** 2024-01-15T13:00:00Z
