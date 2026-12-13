---
name: design-planning-skill
description: How to create implementation plans and ADRs for ServiceForge features
applies_to: design-agent
---

# Design Planning Skill

This skill teaches you how to create high-quality implementation plans and Architecture Decision Records (ADRs) for ServiceForge features.

## Implementation Plan Template

Every implementation plan must have these sections in this order:

### 1. Affected Paths

List EVERY file that will be created or modified. Be exhaustive and specific.

**Format:**
```markdown
## Affected Paths

### Backend (Created)
- `backend/src/main/java/com/serviceforge/model/NewEntity.java`
- `backend/src/main/java/com/serviceforge/dto/NewRequest.java`

### Backend (Modified)
- `backend/src/main/java/com/serviceforge/service/ExistingService.java`
- `backend/src/main/java/com/serviceforge/controller/ExistingController.java`

### Frontend (Created)
- `frontend/src/app/new-feature/new-feature.component.ts`
- `frontend/src/app/new-feature/new-feature.component.html`

### Frontend (Modified)
- `frontend/src/app/services/existing.service.ts`

### Tests (Created)
- `backend/src/test/java/com/serviceforge/controller/NewAcceptanceTest.java`
- `frontend/src/app/new-feature/new-feature.component.spec.ts`
```

**Guidelines:**
- Separate "Created" from "Modified"
- Group by area: Backend, Frontend, Tests
- Use full paths from project root
- If a file exists, verify it before listing as "Created"

### 2. API/Data Changes

Document every API and data model change.

**Format:**
```markdown
## API/Data Changes

### New Endpoints

**PUT /api/parts/{partId}/threshold**
- Request: `{ "threshold": number }`
- Response: `StockSummary` (200) or `ApiError` (400/404)
- Purpose: Update low-stock threshold for a part

### Modified Endpoints

**GET /api/parts/summary**
- Response: Added `lowStockWarning: boolean` field to StockSummary
- Behavior: Returns true when available < threshold (if threshold > 0)

### Data Model Changes

**MockDataStore.java**
- New field: `Map<Integer, Integer> partThresholds` (partId → threshold)
- New method: `setPartThreshold(int partId, int threshold)`
- New method: `getPartThreshold(int partId)`

**StockSummary.java (DTO)**
- New field: `boolean lowStockWarning`
- Computed based on available < threshold
```

**Guidelines:**
- Document request/response shapes
- Note HTTP status codes
- Explain new vs. modified behavior
- Include DTO field types
- Describe computed fields

### 3. Task Breakdown

Break the feature into 4-6 concrete tasks in dependency order.

**Format:**
```markdown
## Task Breakdown

### Task 1: Backend Data Model (Foundation)
- Add `partThresholds` map to MockDataStore
- Add getter/setter methods
- Seed test data with default threshold = 0
- **Dependencies:** None
- **Can parallelize:** No (foundation for other tasks)

### Task 2: Backend Threshold Update Endpoint
- Create `ThresholdUpdateRequest.java` DTO
- Add validation (threshold >= 0)
- Add `PUT /api/parts/{partId}/threshold` to PartsReservationController
- Add service method in PartsReservationService
- **Dependencies:** Task 1
- **Can parallelize:** No

### Task 3: Backend Low Stock Detection
- Modify StockSummary to include `lowStockWarning` boolean
- Implement logic: `available < threshold && threshold > 0`
- Update GET /api/parts/summary to compute warning flag
- **Dependencies:** Task 1
- **Can parallelize:** With Task 2

### Task 4: Frontend Model Update
- Add `lowStockWarning` field to ReservationModel interface
- Update service to pass through the field
- **Dependencies:** Task 3 (backend complete)
- **Can parallelize:** No

### Task 5: Frontend UI Warning Indicator
- Add warning icon (⚠️) to parts-reservation component template
- Show icon when `lowStockWarning === true`
- Style with warning color (amber/orange)
- **Dependencies:** Task 4
- **Can parallelize:** No

### Task 6: Tests
- Backend: Test threshold update validation, low stock detection
- Frontend: Test warning indicator shows/hides correctly
- Acceptance: End-to-end threshold update + warning display
- **Dependencies:** Tasks 1-5
- **Can parallelize:** Backend and frontend tests can be parallel
```

**Guidelines:**
- 4-6 tasks (not too granular, not too coarse)
- Order by dependencies (models → services → controllers → UI)
- Note which tasks can be done in parallel
- Each task should be independently testable
- Label foundation tasks clearly

### 4. Tradeoffs

Explain design choices and alternatives.

**Format:**
```markdown
## Tradeoffs

### Chosen: Advisory-only warnings (non-blocking)
**Why:** Spec says warnings are for awareness, not enforcement. Blocking would change reservation behavior.
**Alternative:** Make warnings blocking (reject reservations below threshold). Rejected because spec doesn't require it.
**Impact:** Users see warnings but can still reserve. Future feature could add blocking mode.

### Chosen: Threshold stored separately from Part entity
**Why:** Keeps threshold configuration independent of core part data. Easier to add bulk threshold updates later.
**Alternative:** Add threshold field to Part entity. Rejected because it couples configuration with master data.
**Impact:** One additional map in MockDataStore. Negligible memory/performance impact.
```

**Guidelines:**
- Explain the choice, the alternative, the reason
- Reference the spec when applicable
- Note future extensibility considerations
- Acknowledge performance/complexity impacts

### 5. Risks

Identify potential problems and mitigation strategies.

**Format:**
```markdown
## Risks

### Risk: Existing features rely on StockSummary shape
**Impact:** Adding `lowStockWarning` field might break existing consumers
**Mitigation:** 
- Review all callers of GET /api/parts/summary
- Ensure frontend handles new field gracefully (TypeScript will catch)
- Run full test suite before merging

### Risk: No validation on threshold value range
**Impact:** Negative thresholds or extremely large values could cause confusion
**Mitigation:**
- Add validation: threshold >= 0 and <= onHand
- Return 400 with clear error message
- Document valid range in API comments

### Risk: Threshold data lost on restart (in-memory only)
**Impact:** Users must reconfigure thresholds after every restart
**Mitigation:**
- Document this limitation in feature spec
- Accept as known constraint (no database in this repo)
- Future: Add threshold persistence if database added
```

**Guidelines:**
- Identify breaking changes, edge cases, limitations
- State impact clearly
- Provide concrete mitigation (not just "be careful")
- Distinguish "fix now" vs. "accept as constraint"

### 6. Test Approach

Explain how each DoD item will be verified.

**Format:**
```markdown
## Test Approach

### Backend Unit Tests (PartsReservationAcceptanceTest.java)
- **DoD 1:** Backend accepts threshold update
  - Test: `PUT /api/parts/1/threshold` with valid value returns 200
  - Test: Threshold is persisted and retrievable
- **DoD 2:** Backend validates threshold
  - Test: Negative threshold returns 400
  - Test: Unknown partId returns 404
- **DoD 3:** Backend detects low stock
  - Test: When available < threshold, lowStockWarning = true
  - Test: When available >= threshold, lowStockWarning = false
  - Test: When threshold = 0, lowStockWarning = false (disabled)

### Frontend Component Tests (parts-reservation.component.spec.ts)
- **DoD 4:** UI displays warning indicator
  - Test: When lowStockWarning = true, warning icon visible
  - Test: When lowStockWarning = false, warning icon hidden
- **DoD 5:** Warning styling correct
  - Test: Warning icon has amber color class

### Acceptance Test (End-to-End)
- Create part with stock = 5
- Set threshold = 10
- Verify GET /api/parts/summary shows lowStockWarning = true
- Verify frontend displays warning icon
- Increase stock to 15
- Verify warning disappears
```

**Guidelines:**
- Map each DoD item to specific test cases
- Cover happy path + edge cases + error cases
- Specify test file locations
- Note acceptance/integration test scenarios

### 7. Open Decisions

List questions needing human input before implementation.

**Format:**
```markdown
## Open Decisions

### Decision 1: What icon should represent low stock warning?
**Options:** ⚠️ (warning triangle), ⚡ (bolt), 📉 (chart down), 🔔 (bell)
**Recommendation:** ⚠️ (universal warning symbol)
**Needs:** Human approval

### Decision 2: Should threshold be part-specific or global?
**Current spec:** Implies per-part threshold (PUT /api/parts/{partId}/threshold)
**Question:** Do we also need a global default threshold?
**Impact:** If yes, need additional endpoint and fallback logic
**Needs:** Human clarification
```

**Guidelines:**
- Only list decisions that BLOCK implementation
- Provide recommendation when possible
- Explain impact of each option
- Don't use this as "nice to have" wishlist

---

## ADR Template

Every feature needs an Architecture Decision Record (ADR).

### ADR Structure

```markdown
# Feature N — <Feature Name> ADR

**Status:** Proposed (awaiting design approval)

**Related specification:** [Feature N — <Name>](../../features/feature-N-<slug>.md)

## Context

[1-2 paragraphs: What problem are we solving? What constraints exist? What's the current state?]

Example:
"Parts reservation currently shows available stock but doesn't warn users when stock is low. Users want advance notice before stock reaches zero. The system is in-memory only (no database), uses Spring Boot backend with Angular frontend, and must maintain the existing no-over-reservation rule."

## Decision

[Bullet list of specific architectural decisions]

Example:
- **Frontend:** Add threshold configuration UI with numeric input (0 = disabled)
- **Backend:** Store thresholds in separate map, independent of Part entity
- **API:** Add PUT /api/parts/{partId}/threshold endpoint with validation
- **Detection:** Compute lowStockWarning flag in StockSummary when available < threshold
- **Behavior:** Advisory only (non-blocking), warnings don't prevent reservations

## Reason

[Explain WHY these decisions were made - rationale, alternatives considered, tradeoffs accepted]

Example:
"Storing thresholds separately keeps configuration independent from master part data, making bulk updates easier in the future. Advisory-only warnings match the spec's intent (awareness, not enforcement) and avoid changing reservation behavior. Computing the warning flag on-demand (rather than storing it) ensures it's always current as reservations change availability."

## Impact

[Document consequences, risks, and mitigation]

Example:
"**Risk:** Thresholds lost on restart (in-memory). **Mitigation:** Document as known limitation; acceptable for training boilerplate. **Risk:** No bulk threshold update. **Mitigation:** Accept for now; future feature can add if needed. **Impact:** One additional map in MockDataStore with negligible memory cost."
```

### ADR Guidelines

1. **Status line:**
   - Use "Proposed" initially (before design approval)
   - After approval: "Approved"
   - If superseded: "Superseded by Feature X"

2. **Context section:**
   - Frame the problem, don't jump to solution
   - State constraints clearly (no database, in-memory, etc.)
   - Reference related features/rules

3. **Decision section:**
   - Be specific: "Add X to Y" not "update backend"
   - Organize by layer/area (Frontend, Backend, API, Data Model)
   - Focus on "what" not "how" (how is in implementation-plan)

4. **Reason section:**
   - Explain the "why" behind each decision
   - Mention alternatives considered and why rejected
   - Reference the spec when decisions flow from requirements

5. **Impact section:**
   - Call out risks explicitly
   - State mitigation for each risk
   - Note performance/memory/complexity impacts
   - Acknowledge limitations (like in-memory data loss)

---

## Task Breakdown Best Practices

### Dependency Order Rules

**Backend First:**
1. Data model (entities, MockDataStore changes)
2. Services (business logic)
3. Controllers (REST endpoints)
4. DTOs (request/response shapes)

**Frontend Second:**
5. Models/interfaces (match backend DTOs)
6. Services (HTTP calls)
7. Components (UI)

**Tests Last:**
8. Backend tests
9. Frontend tests  
10. Acceptance tests

**Can Parallelize:**
- Backend service + controller if interface clear
- Backend tests + frontend tests
- Multiple frontend components if independent

**Cannot Parallelize:**
- Backend before frontend (frontend depends on API)
- Data model before services (services depend on data)
- Tests before code (need something to test)

### Task Sizing

**Too Small (avoid):**
- "Add import statement"
- "Change variable name"
- "Format code"

**Too Large (avoid):**
- "Implement entire backend"
- "Build complete feature"
- "Do everything"

**Just Right:**
- "Add threshold field to MockDataStore with getter/setter"
- "Create PUT /api/parts/{partId}/threshold endpoint with validation"
- "Add warning indicator to parts-reservation component"

**Rule of Thumb:** Each task should:
- Take 15-45 minutes to implement
- Produce 1-3 file changes
- Be independently testable
- Have clear success criteria

---

## Common Mistakes to Avoid

### ❌ Don't: Vague file lists
```markdown
## Affected Paths
- Some backend files
- Frontend component
- Tests
```

### ✅ Do: Specific file paths
```markdown
## Affected Paths

### Backend (Modified)
- backend/src/main/java/com/serviceforge/data/MockDataStore.java
- backend/src/main/java/com/serviceforge/service/PartsReservationService.java
```

---

### ❌ Don't: Generic tasks
```markdown
### Task 1: Update backend
- Change the backend to support the feature
```

### ✅ Do: Specific tasks with dependencies
```markdown
### Task 1: Backend Data Model (Foundation)
- Add `partThresholds` map to MockDataStore
- Add getter/setter methods
- **Dependencies:** None
```

---

### ❌ Don't: Skip tradeoffs
```markdown
## Tradeoffs
We chose the best approach.
```

### ✅ Do: Explain choices vs. alternatives
```markdown
## Tradeoffs

### Chosen: Advisory-only warnings
**Alternative:** Blocking mode (reject reservations below threshold)
**Why chosen:** Spec says warnings are for awareness, not enforcement
**Impact:** Users see warnings but can still reserve
```

---

### ❌ Don't: Ignore risks
```markdown
## Risks
None identified.
```

### ✅ Do: Identify and mitigate
```markdown
## Risks

### Risk: StockSummary shape change breaks consumers
**Mitigation:** Run full test suite, TypeScript will catch type errors
```

---

## Quality Checklist

Before submitting your design, verify:

- [ ] All DESIGN_SECTIONS present
- [ ] Affected paths are exhaustive and accurate
- [ ] Task breakdown is 4-6 tasks in dependency order
- [ ] Each task has dependencies noted
- [ ] Tradeoffs explain alternatives and reasoning
- [ ] Risks have concrete mitigation strategies
- [ ] Test approach maps to every DoD item
- [ ] ADR has all four sections (Context, Decision, Reason, Impact)
- [ ] No scope creep beyond the spec
- [ ] All `pipeline/rules/*.md` rules addressed if applicable
- [ ] File paths use forward slashes and are from project root
- [ ] Token budget not exceeded (60K input / 12K output)

---

**Remember:** A good design gives developer-agent a clear roadmap. If the developer has to make architectural choices, the design wasn't specific enough.
