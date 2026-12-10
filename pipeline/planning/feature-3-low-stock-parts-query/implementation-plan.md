# Feature 3 — Low-Stock Parts Query — Implementation Plan

## Overview

This plan implements a read-only backend endpoint `GET /api/parts/low-stock?threshold={n}` that filters parts by available stock below a dispatcher-supplied threshold. The implementation reuses existing Feature 2 infrastructure (stock calculation, DTOs) and adds minimal new code.

**Complexity:** Low — single endpoint, simple filtering logic, no new models  
**Risk:** Low — read-only operation, well-defined scope, existing patterns  
**Estimated effort:** 2-3 hours (implementation + tests)

---

## Implementation Strategy

### Approach

**Add method to existing controller** rather than new controller:
- ✅ Keeps parts-related endpoints together
- ✅ Reuses existing service layer
- ✅ Minimal file changes
- ✅ Follows Feature 2 pattern

**Service layer filtering:**
- Call existing `mockDataStore.getAllStock()`
- Filter in Java stream with `available < threshold`
- Sort by `partId` ascending
- Return list of `StockSummary`

**Controller layer validation:**
- Extract `threshold` from `@RequestParam`
- Validate: required, positive integer
- Return `400` with `ApiError` for invalid input
- Return `200` with filtered list for valid request

---

## File Changes

### 1. Add Service Method

**File:** `backend/src/main/java/com/serviceforge/service/PartsReservationService.java`

**Add method:**
```java
public List<StockSummary> getLowStockParts(int threshold) {
    return mockDataStore.getAllStock().stream()
        .filter(summary -> summary.available() < threshold)
        .sorted(Comparator.comparingLong(StockSummary::partId))
        .collect(Collectors.toList());
}
```

**Why in service layer:**
- Keeps controller thin (single responsibility)
- Testable independently
- Reuses existing `getAllStock()` synchronization
- Follows Feature 2 pattern

**No changes needed in MockDataStore:**
- Existing `getAllStock()` already synchronized
- Already returns `List<StockSummary>`
- Filtering is application logic, not data access

---

### 2. Add Controller Endpoint

**File:** `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java`

**Add endpoint method:**
```java
@GetMapping("/api/parts/low-stock")
public ResponseEntity<?> getLowStockParts(
    @RequestParam(required = false) Integer threshold
) {
    // Validation
    if (threshold == null) {
        return ResponseEntity.badRequest()
            .body(new ApiError("Threshold parameter is required"));
    }
    if (threshold <= 0) {
        return ResponseEntity.badRequest()
            .body(new ApiError("Threshold must be a positive integer"));
    }
    
    // Business logic
    List<StockSummary> lowStock = partsReservationService.getLowStockParts(threshold);
    
    return ResponseEntity.ok(lowStock);
}
```

**Validation strategy:**
- Use `@RequestParam(required = false)` to detect missing parameter
- Check for `null` → "Threshold parameter is required"
- Check for `<= 0` → "Threshold must be a positive integer"
- Spring automatically handles non-integer parsing (returns 400)

**Why extend existing controller:**
- Parts-related endpoint, same domain
- Reuses same service injection
- No need for separate `@RestController`
- Keeps API surface area organized

---

### 3. Add Controller Tests

**File:** `backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java`

**Test cases to add:**

```java
// Happy path tests
@Test
void getLowStockParts_withThreshold5_returnsMatchingParts() { }

@Test
void getLowStockParts_withHighThreshold_returnsAllParts() { }

@Test
void getLowStockParts_withThreshold1_returnsOnlyZeroStock() { }

@Test
void getLowStockParts_noMatchingParts_returnsEmptyArray() { }

@Test
void getLowStockParts_resultsAreSortedByPartId() { }

// Validation tests
@Test
void getLowStockParts_missingThreshold_returns400() { }

@Test
void getLowStockParts_zeroThreshold_returns400() { }

@Test
void getLowStockParts_negativeThreshold_returns400() { }

@Test
void getLowStockParts_nonIntegerThreshold_returns400() { }

// Consistency tests
@Test
void getLowStockParts_availableMatchesGetAllParts() { }

@Test
void getLowStockParts_isReadOnly_doesNotModifyState() { }
```

**Testing approach:**
- Use `@SpringBootTest` with `@AutoConfigureMockMvc`
- Seed parts with known stock via `MockDataStore`
- Call endpoint via `MockMvc.perform(get(...))`
- Assert response status, body structure, filtering logic
- Verify read-only by calling twice, asserting same results

**Edge case coverage:**
- Threshold at exact boundary (available = threshold → not included)
- Very large threshold (all parts returned)
- Empty store (no parts exist)
- Single part scenarios

---

### 4. Add Service Tests

**File:** `backend/src/test/java/com/serviceforge/service/PartsReservationServiceTest.java`

**Test cases to add:**

```java
@Test
void getLowStockParts_withThreshold5_filtersCorrectly() { }

@Test
void getLowStockParts_resultsAreSortedByPartId() { }

@Test
void getLowStockParts_emptyResult_whenNoMatches() { }

@Test
void getLowStockParts_usesCurrentAvailableCalculation() { }
```

**Why test at service layer:**
- Unit test filtering logic independently
- Faster than integration tests
- Can mock `MockDataStore` if needed
- Validates business logic without HTTP layer

---

## Implementation Steps

### Phase 1: Service Layer (30 min)

1. **Add method to `PartsReservationService`**
   - `getLowStockParts(int threshold)`
   - Stream + filter + sort pattern
   - Return `List<StockSummary>`

2. **Write service unit tests**
   - Cover filtering logic
   - Test sorting
   - Test empty results

3. **Verify tests pass**
   ```bash
   cd backend
   mvn test -Dtest=PartsReservationServiceTest
   ```

### Phase 2: Controller Layer (45 min)

1. **Add endpoint to `PartsReservationController`**
   - `@GetMapping("/api/parts/low-stock")`
   - Parameter validation
   - Call service method
   - Return response

2. **Write controller integration tests**
   - Cover all acceptance criteria
   - Test validation edge cases
   - Test read-only guarantee

3. **Verify tests pass**
   ```bash
   mvn test -Dtest=PartsReservationControllerTest
   ```

### Phase 3: Integration Testing (30 min)

1. **Start backend locally**
   ```bash
   mvn spring-boot:run
   ```

2. **Manual testing with curl/Postman**
   ```bash
   # Valid request
   curl "http://localhost:8080/api/parts/low-stock?threshold=5"
   
   # Missing parameter
   curl "http://localhost:8080/api/parts/low-stock"
   
   # Invalid threshold
   curl "http://localhost:8080/api/parts/low-stock?threshold=0"
   curl "http://localhost:8080/api/parts/low-stock?threshold=-1"
   curl "http://localhost:8080/api/parts/low-stock?threshold=abc"
   ```

3. **Verify responses match spec**
   - Check JSON structure
   - Verify filtering logic
   - Confirm error messages

4. **Cross-check with existing endpoints**
   ```bash
   # Compare available values
   curl "http://localhost:8080/api/parts"
   curl "http://localhost:8080/api/parts/low-stock?threshold=100"
   ```

### Phase 4: Documentation (15 min)

1. **Update README.md**
   - Add endpoint to Quick start section
   - Document query parameter
   - Show example request/response

2. **Create decisions file** (if any design decisions made)
   - `pipeline/decisions/feature-3-decisions.md`

---

## Code Snippets

### Service Method (Full Implementation)

```java
// In PartsReservationService.java

import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

public List<StockSummary> getLowStockParts(int threshold) {
    return mockDataStore.getAllStock().stream()
        .filter(summary -> summary.available() < threshold)
        .sorted(Comparator.comparingLong(StockSummary::partId))
        .collect(Collectors.toList());
}
```

**Why this implementation:**
- ✅ Reuses existing synchronized `getAllStock()`
- ✅ Declarative filtering with streams
- ✅ Explicit sorting for consistency
- ✅ No state mutation
- ✅ Type-safe with records

---

### Controller Method (Full Implementation)

```java
// In PartsReservationController.java

@GetMapping("/api/parts/low-stock")
public ResponseEntity<?> getLowStockParts(
    @RequestParam(required = false) Integer threshold
) {
    // Validation: required parameter
    if (threshold == null) {
        return ResponseEntity.badRequest()
            .body(new ApiError("Threshold parameter is required"));
    }
    
    // Validation: positive integer
    if (threshold <= 0) {
        return ResponseEntity.badRequest()
            .body(new ApiError("Threshold must be a positive integer"));
    }
    
    // Business logic
    List<StockSummary> lowStockParts = partsReservationService.getLowStockParts(threshold);
    
    // Success response
    return ResponseEntity.ok(lowStockParts);
}
```

**Why this implementation:**
- ✅ Uses existing `ApiError` DTO
- ✅ Clear validation order (null → non-positive)
- ✅ Single responsibility (validation + delegation)
- ✅ Explicit error messages from spec
- ✅ Spring handles non-integer parsing automatically

---

### Example Test (Controller)

```java
@Test
void getLowStockParts_withThreshold5_returnsMatchingParts() throws Exception {
    // Given: parts with known stock
    // Part 101: 10 on-hand, 3 reserved → 7 available
    // Part 102: 5 on-hand, 2 reserved → 3 available  
    // Part 103: 2 on-hand, 2 reserved → 0 available
    
    // When: query with threshold 5
    mockMvc.perform(get("/api/parts/low-stock")
            .param("threshold", "5"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$", hasSize(2)))
        .andExpect(jsonPath("$[0].partId").value(102))
        .andExpect(jsonPath("$[0].available").value(3))
        .andExpect(jsonPath("$[1].partId").value(103))
        .andExpect(jsonPath("$[1].available").value(0));
}

@Test
void getLowStockParts_missingThreshold_returns400() throws Exception {
    mockMvc.perform(get("/api/parts/low-stock"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.message").value("Threshold parameter is required"));
}

@Test
void getLowStockParts_zeroThreshold_returns400() throws Exception {
    mockMvc.perform(get("/api/parts/low-stock")
            .param("threshold", "0"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.message").value("Threshold must be a positive integer"));
}
```

---

## Testing Strategy

### Unit Tests (Service Layer)
**File:** `PartsReservationServiceTest.java`

| Test | Purpose |
|------|---------|
| `getLowStockParts_withThreshold5_filtersCorrectly` | Verify filtering logic |
| `getLowStockParts_resultsAreSortedByPartId` | Verify sorting |
| `getLowStockParts_emptyResult_whenNoMatches` | Edge case: no matches |
| `getLowStockParts_usesCurrentAvailableCalculation` | Consistency with Feature 2 |

**Coverage target:** 100% of service method

---

### Integration Tests (Controller Layer)
**File:** `PartsReservationControllerTest.java`

| Test Category | Tests | Purpose |
|---------------|-------|---------|
| **Happy path** | 5 tests | Valid queries return correct results |
| **Validation** | 4 tests | Invalid inputs return 400 |
| **Consistency** | 2 tests | Results match other endpoints, read-only |

**Coverage target:** All 14 acceptance criteria

---

### Manual Testing
**When:** After automated tests pass

| Scenario | Command | Expected |
|----------|---------|----------|
| Valid query | `curl ".../low-stock?threshold=5"` | 200 + filtered parts |
| Missing param | `curl ".../low-stock"` | 400 + error message |
| Zero threshold | `curl ".../low-stock?threshold=0"` | 400 + error message |
| Non-integer | `curl ".../low-stock?threshold=abc"` | 400 + Spring error |
| High threshold | `curl ".../low-stock?threshold=999"` | 200 + all parts |

---

## Risk Assessment

### Low Risks ✅

1. **Simple filtering logic** - Stream API, well-understood
2. **Reuses existing infrastructure** - No new data structures
3. **Read-only operation** - Cannot break existing state
4. **Well-defined validation** - Clear error cases
5. **Existing test patterns** - Follow Feature 2 structure

### Potential Issues ⚠️

| Issue | Mitigation |
|-------|------------|
| **Spring parameter parsing** | Use `required=false` to detect missing; handle null explicitly |
| **Sorting consistency** | Explicit `Comparator.comparingLong()` for deterministic order |
| **Concurrency** | Reuse existing synchronized `getAllStock()` from Feature 2 |
| **Empty result ambiguity** | Spec explicitly says `[]` with 200, not 404 |
| **Non-integer input** | Spring's default 400 response is acceptable; document in tests |

---

## Dependencies

### Existing Code (No Changes)
- ✅ `MockDataStore.getAllStock()` - reused as-is
- ✅ `StockSummary` DTO - reused as-is
- ✅ `ApiError` DTO - reused as-is
- ✅ Feature 2 stock calculation - `available = onHand - reserved`

### Modified Files
- 🔧 `PartsReservationService.java` - add 1 method
- 🔧 `PartsReservationController.java` - add 1 endpoint
- 🔧 `PartsReservationServiceTest.java` - add 4 tests
- 🔧 `PartsReservationControllerTest.java` - add 11 tests

### New Files
- 📄 `pipeline/planning/feature-3-low-stock-parts-query/implementation-plan.md` (this file)
- 📄 `pipeline/decisions/feature-3-decisions.md` (if needed)

---

## Success Criteria

**Feature 3 implementation is complete when:**

1. ✅ Service method `getLowStockParts(int threshold)` exists and is tested
2. ✅ Controller endpoint `GET /api/parts/low-stock` exists and is tested
3. ✅ All 14 acceptance criteria pass (covered by automated tests)
4. ✅ All new tests pass: `mvn test` exits 0
5. ✅ Manual curl testing validates behavior
6. ✅ README.md documents the new endpoint
7. ✅ No existing tests are broken
8. ✅ Code follows existing patterns from Feature 2

---

## Rollback Plan

If issues arise during implementation:

1. **Service method issues** → Revert `PartsReservationService.java`
2. **Controller issues** → Revert `PartsReservationController.java`
3. **Test failures** → Fix tests, don't ship broken tests
4. **Integration issues** → Feature is read-only, safe to disable endpoint

**No database migrations or state changes**, so rollback is trivial.

---

## Acceptance Criteria Mapping

| AC # | Test File | Test Method |
|------|-----------|-------------|
| AC-1 | Controller | `getLowStockParts_withThreshold5_returnsMatchingParts` |
| AC-2 | Controller | `getLowStockParts_withHighThreshold_returnsAllParts` |
| AC-3 | Controller | `getLowStockParts_withThreshold1_returnsOnlyZeroStock` |
| AC-4 | Controller | `getLowStockParts_noMatchingParts_returnsEmptyArray` |
| AC-5 | Controller | `getLowStockParts_availableMatchesGetAllParts` |
| AC-6 | Controller | `getLowStockParts_withThreshold5_returnsMatchingParts` (body check) |
| AC-7 | Controller | `getLowStockParts_missingThreshold_returns400` |
| AC-8 | Controller | `getLowStockParts_zeroThreshold_returns400` |
| AC-9 | Controller | `getLowStockParts_negativeThreshold_returns400` |
| AC-10 | Controller | `getLowStockParts_nonIntegerThreshold_returns400` |
| AC-11 | Service | `getLowStockParts_nonNumericThreshold_handled` (Spring) |
| AC-12 | Controller | `getLowStockParts_isReadOnly_doesNotModifyState` |
| AC-13 | Service | `getLowStockParts_resultsAreSortedByPartId` |
| AC-14 | Controller | `getLowStockParts_existingEndpointsUnaffected` |

---

## Timeline Estimate

| Phase | Duration | Cumulative |
|-------|----------|------------|
| Service implementation + tests | 30 min | 30 min |
| Controller implementation + tests | 45 min | 1h 15min |
| Integration testing | 30 min | 1h 45min |
| Documentation | 15 min | 2h |
| **Total** | **~2 hours** | |

**Contingency:** +1 hour for unexpected issues = **3 hours max**

---

## Post-Implementation Checklist

- [ ] Service method implemented and tested
- [ ] Controller endpoint implemented and tested
- [ ] All 14 acceptance criteria passing
- [ ] `mvn test` passes with 0 failures
- [ ] Manual curl testing successful
- [ ] README.md updated
- [ ] No regressions in existing tests
- [ ] Code reviewed (self or peer)
- [ ] Ready for Tester stage

---

**Design Status:** ✅ Ready for human approval before proceeding to Developer stage
