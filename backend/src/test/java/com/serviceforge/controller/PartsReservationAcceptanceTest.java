package com.serviceforge.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.serviceforge.ServiceForgeApplication;
import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.service.PartsReservationService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.http.MediaType;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;

import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** Feature 2 baseline Definition-of-Done checks, through the HTTP controller. */
class PartsReservationAcceptanceTest {
    private final ObjectMapper json = new ObjectMapper();
    private MockDataStore store;
    private MockMvc http;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
        http = MockMvcBuilders.standaloneSetup(
                new PartsReservationController(new PartsReservationService(store))).build();
    }

    private String payload(long part, long job, String quantity) {
        return "{\"partId\":" + part + ",\"jobId\":" + job + ",\"quantity\":" + quantity + "}";
    }

    private MvcResult reserve(String key, String body) throws Exception {
        var request = post("/api/reservations").contentType(MediaType.APPLICATION_JSON).content(body);
        if (key != null) request.header("Idempotency-Key", key);
        return http.perform(request).andReturn();
    }

    private JsonNode body(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString());
    }

    private JsonNode stock(long part) throws Exception {
        MvcResult result = http.perform(get("/api/parts/{id}/stock", part)).andReturn();
        assertEquals(200, result.getResponse().getStatus());
        return body(result);
    }

    private void error(MvcResult result, int status) throws Exception {
        assertEquals(status, result.getResponse().getStatus());
        assertTrue(body(result).path("message").isTextual(), "ApiError must have a message");
        assertFalse(body(result).path("message").asText().isBlank());
    }

    private JsonNode success(MvcResult result, int requested, int reserved, int unfilled,
                             String outcome) throws Exception {
        assertEquals(201, result.getResponse().getStatus());
        JsonNode response = body(result);
        assertEquals(requested, response.path("requestedQuantity").asInt(-1));
        assertEquals(reserved, response.path("reservedQuantity").asInt(-1));
        assertEquals(unfilled, response.path("unfilledQuantity").asInt(-1));
        assertEquals(outcome, response.path("outcome").asText());
        return response;
    }

    @Test
    void partsListReportsCurrentStockForEachPart() throws Exception {
        MvcResult initial = http.perform(get("/api/parts")).andReturn();
        assertEquals(200, initial.getResponse().getStatus());
        JsonNode parts = body(initial);
        assertEquals(3, parts.size());
        assertEquals(stock(101), parts.get(0));
        assertEquals(stock(102), parts.get(1));
        assertEquals(stock(103), parts.get(2));
        assertEquals(0, parts.get(2).path("available").asInt());

        success(reserve("list-update", payload(101, 1, "4")), 4, 4, 0, "RESERVED");
        MvcResult updated = http.perform(get("/api/parts")).andReturn();
        assertEquals(200, updated.getResponse().getStatus());
        assertEquals(stock(101), body(updated).get(0));
        assertEquals(4, body(updated).get(0).path("reserved").asInt());
        assertEquals(6, body(updated).get(0).path("available").asInt());
    }

    @Test
    void stockCheckReportsOnHandReservedAndAvailable() throws Exception {
        success(reserve("one", payload(101, 1, "3")), 3, 3, 0, "RESERVED");
        JsonNode s = stock(101);
        assertEquals(101, s.path("partId").asInt());
        assertEquals(10, s.path("onHand").asInt(-1));
        assertEquals(3, s.path("reserved").asInt(-1));
        assertEquals(7, s.path("available").asInt(-1));
    }

    @Test
    void reservationOfFourFromSevenLeavesThreeAvailable() throws Exception {
        success(reserve("setup-seven", payload(101, 2, "3")), 3, 3, 0, "RESERVED");

        success(reserve("reserve-four", payload(101, 1, "4")), 4, 4, 0, "RESERVED");
        JsonNode remaining = stock(101);
        assertEquals(10, remaining.path("onHand").asInt(-1));
        assertEquals(7, remaining.path("reserved").asInt(-1));
        assertEquals(3, remaining.path("available").asInt(-1));
    }

    @Test
    void fullAndExactRequestsSucceedAndInsufficientStockIsRejected() throws Exception {
        success(reserve("full", payload(101, 1, "4")), 4, 4, 0, "RESERVED");
        assertEquals(6, stock(101).path("available").asInt());
        success(reserve("exact", payload(101, 1, "6")), 6, 6, 0, "RESERVED");
        assertEquals(0, stock(101).path("available").asInt());
        error(reserve("insufficient", payload(102, 1, "5")), 409);
        JsonNode s = stock(102);
        assertEquals(3, s.path("onHand").asInt());
        assertEquals(0, s.path("reserved").asInt());
        assertEquals(3, s.path("available").asInt());
    }

    @Test
    void zeroStockRejectedWithoutStateChange() throws Exception {
        JsonNode before = stock(103);
        var jobsBefore = store.getDispatchJobs();
        assertEquals(0, before.path("onHand").asInt());
        error(reserve("zero", payload(103, 1, "5")), 409);
        assertEquals(before, stock(103));
        assertEquals(jobsBefore, store.getDispatchJobs());
    }

    @Test
    void reservationDoesNotApplyTravelBufferToAlreadyScheduledJobs() throws Exception {
        LocalDateTime start = LocalDateTime.of(2030, 1, 1, 10, 0);
        store.save(new Job(50L, 1L, "First", start, start.plusHours(1), JobStatus.SCHEDULED));
        store.save(new Job(51L, 1L, "Second", start.plusHours(1),
                start.plusHours(2), JobStatus.SCHEDULED));

        success(reserve("first-job", payload(101, 50, "1")), 1, 1, 0, "RESERVED");
        success(reserve("second-job", payload(101, 51, "1")), 1, 1, 0, "RESERVED");
        assertEquals(2, stock(101).path("reserved").asInt(-1));
    }

    @Test
    void reservationsForDifferentJobsAggregate() throws Exception {
        success(reserve("a", payload(101, 1, "2")), 2, 2, 0, "RESERVED");
        success(reserve("b", payload(101, 2, "3")), 3, 3, 0, "RESERVED");
        assertEquals(5, stock(101).path("reserved").asInt());
        assertEquals(5, stock(101).path("available").asInt());
    }

    @Test
    void invalidQuantitiesAndUnknownReferencesDoNotChangeState() throws Exception {
        JsonNode before = stock(101);
        for (String q : List.of("0", "-1", "1.5", "null", "\"not-a-number\"")) {
            error(reserve("invalid-" + q, payload(101, 1, q)), 400);
            assertEquals(before, stock(101));
        }
        error(reserve("unknown-part", payload(99999, 1, "1")), 404);
        error(reserve("unknown-job", payload(101, 99999, "1")), 404);
        assertEquals(before, stock(101));
    }

    @Test
    void completedAndCancelledJobsCannotReceiveReservations() throws Exception {
        JsonNode before = stock(101);
        for (JobStatus status : List.of(JobStatus.COMPLETED, JobStatus.CANCELLED)) {
            store.getAllJobs().get(0).setStatus(status);
            error(reserve("job-" + status, payload(101, 1, "1")), 409);
            assertEquals(before, stock(101));
        }
    }

    @Test
    void twoRequestsForTheLastUnitHaveExactlyOneWinner() throws Exception {
        success(reserve("setup-last-unit", payload(101, 1, "9")), 9, 9, 0, "RESERVED");
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<MvcResult>> results = new ArrayList<>();
        try {
            for (int i = 0; i < 2; i++) {
                final int requestNumber = i;
                results.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) throw new AssertionError("start timed out");
                    return reserve("last-unit-" + requestNumber, payload(101, requestNumber + 1, "1"));
                }));
            }
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            int successes = 0;
            int conflicts = 0;
            for (Future<MvcResult> result : results) {
                MvcResult response = result.get(10, TimeUnit.SECONDS);
                if (response.getResponse().getStatus() == 201) {
                    success(response, 1, 1, 0, "RESERVED");
                    successes++;
                } else {
                    error(response, 409);
                    conflicts++;
                }
            }
            assertEquals(1, successes);
            assertEquals(1, conflicts);
            assertEquals(10, stock(101).path("reserved").asInt());
            assertEquals(0, stock(101).path("available").asInt());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void failedPublicationDoesNotReserveStockOrClaimTheKey() throws Exception {
        Map<String, Object> reservations = new HashMap<>() {
            private boolean failNextWrite = true;

            @Override
            public Object put(String key, Object value) {
                if (failNextWrite) {
                    failNextWrite = false;
                    throw new UnsupportedOperationException("Simulated publication failure");
                }
                return super.put(key, value);
            }
        };
        ReflectionTestUtils.setField(store, "acceptedReservations", reservations);
        JsonNode before = stock(101);
        ReservationRequest request = new ReservationRequest(101L, 1L, BigDecimal.ONE);

        assertThrows(UnsupportedOperationException.class, () -> store.reserve("failed-write", request));
        assertEquals(before, stock(101));
        assertTrue(reservations.isEmpty());

        success(reserve("failed-write", payload(101, 1, "1")), 1, 1, 0, "RESERVED");
        assertEquals(1, stock(101).path("reserved").asInt());
    }

    @Test
    void concurrentRequestsCannotOverReserve() throws Exception {
        success(reserve("setup", payload(101, 1, "5")), 5, 5, 0, "RESERVED");
        int n = 12;
        ExecutorService pool = Executors.newFixedThreadPool(n);
        CountDownLatch ready = new CountDownLatch(n);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<MvcResult>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < n; i++) {
                final int id = i;
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(10, TimeUnit.SECONDS)) throw new AssertionError("start timed out");
                    return reserve("concurrent-" + id, payload(101, 2, "2"));
                }));
            }
            assertTrue(ready.await(10, TimeUnit.SECONDS));
            start.countDown();
            int allocated = 0;
            for (Future<MvcResult> future : futures) {
                MvcResult result = future.get(15, TimeUnit.SECONDS);
                if (result.getResponse().getStatus() == 201) {
                    JsonNode r = body(result);
                    int reserved = r.path("reservedQuantity").asInt(-1);
                    int unfilled = r.path("unfilledQuantity").asInt(-1);
                    assertEquals(2, reserved);
                    assertEquals(0, unfilled);
                    assertEquals("RESERVED", r.path("outcome").asText());
                    allocated += reserved;
                } else {
                    error(result, 409);
                }
            }
            assertEquals(4, allocated);
            assertEquals(9, stock(101).path("reserved").asInt());
            assertEquals(1, stock(101).path("available").asInt());

            CountDownLatch sameKeyReady = new CountDownLatch(n);
            CountDownLatch sameKeyStart = new CountDownLatch(1);
            List<Future<MvcResult>> retries = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                retries.add(pool.submit(() -> {
                    sameKeyReady.countDown();
                    if (!sameKeyStart.await(10, TimeUnit.SECONDS)) throw new AssertionError("start timed out");
                    return reserve("shared-key", payload(102, 1, "2"));
                }));
            }
            assertTrue(sameKeyReady.await(10, TimeUnit.SECONDS));
            sameKeyStart.countDown();
            JsonNode original = null;
            for (Future<MvcResult> retry : retries) {
                JsonNode response = success(retry.get(15, TimeUnit.SECONDS), 2, 2, 0, "RESERVED");
                if (original == null) original = response;
                else assertEquals(original, response);
            }
            assertEquals(2, stock(102).path("reserved").asInt());
            assertEquals(1, stock(102).path("available").asInt());
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    @Test
    void rejectedInsufficientRequestDoesNotClaimItsIdempotencyKey() throws Exception {
        JsonNode before = stock(102);
        error(reserve("retry-smaller", payload(102, 1, "5")), 409);
        assertEquals(before, stock(102));
        success(reserve("retry-smaller", payload(102, 1, "3")), 3, 3, 0, "RESERVED");
    }

    @Test
    void identicalRequestWithNewKeyUsesCurrentStock() throws Exception {
        String request = payload(102, 1, "2");
        success(reserve("first", request), 2, 2, 0, "RESERVED");
        JsonNode before = stock(102);

        error(reserve("new-key", request), 409);
        assertEquals(before, stock(102));
        assertEquals(2, before.path("reserved").asInt(-1));
        assertEquals(1, before.path("available").asInt(-1));
    }

    @Test
    void restartingApplicationResetsStockAndAcceptedKeys() throws Exception {
        try (var context = new SpringApplicationBuilder(ServiceForgeApplication.class)
                .run("--server.port=0", "--server.address=127.0.0.1", "--spring.main.banner-mode=off")) {
            http = MockMvcBuilders.webAppContextSetup(assertInstanceOf(WebApplicationContext.class, context)).build();
            String originalRequest = payload(102, 1, "1");
            JsonNode original = success(reserve("restart-key", originalRequest), 1, 1, 0, "RESERVED");
            assertEquals(original, success(reserve("restart-key", originalRequest), 1, 1, 0, "RESERVED"));
            assertEquals(1, stock(102).path("reserved").asInt(-1));
            error(reserve("restart-key", payload(102, 1, "2")), 409);
        }

        try (var context = new SpringApplicationBuilder(ServiceForgeApplication.class)
                .run("--server.port=0", "--server.address=127.0.0.1", "--spring.main.banner-mode=off")) {
            http = MockMvcBuilders.webAppContextSetup(assertInstanceOf(WebApplicationContext.class, context)).build();
            JsonNode reset = stock(102);
            assertEquals(3, reset.path("onHand").asInt(-1));
            assertEquals(0, reset.path("reserved").asInt(-1));
            assertEquals(3, reset.path("available").asInt(-1));
            success(reserve("restart-key", payload(102, 1, "2")), 2, 2, 0, "RESERVED");
            assertEquals(2, stock(102).path("reserved").asInt(-1));
        }
    }

    @Test
    void successfulRetryReplaysOriginalResponseEvenAfterStockAndStatusChange() throws Exception {
        String request = payload(102, 1, "3");
        JsonNode first = success(reserve("retry", request), 3, 3, 0, "RESERVED");
        JsonNode before = stock(102);
        store.getAllJobs().get(0).setStatus(JobStatus.COMPLETED);
        MvcResult replay = reserve("retry", request);
        assertEquals(201, replay.getResponse().getStatus());
        assertEquals(first, body(replay));
        assertEquals(before, stock(102));
    }

    @Test
    void successfulKeyConflictsAndRejectedKeysAreReevaluated() throws Exception {
        success(reserve("used", payload(101, 1, "2")), 2, 2, 0, "RESERVED");
        JsonNode before = stock(101);
        JsonNode otherPart = stock(102);
        for (String changed : List.of(payload(102, 1, "2"), payload(101, 2, "2"), payload(101, 1, "3"))) {
            error(reserve("used", changed), 409);
            assertEquals(before, stock(101));
            assertEquals(otherPart, stock(102));
        }
        store.getAllJobs().get(0).setStatus(JobStatus.CANCELLED);
        String request = payload(101, 1, "1");
        error(reserve("rejected", request), 409);
        assertEquals(before, stock(101));
        store.getAllJobs().get(0).setStatus(JobStatus.SCHEDULED);
        success(reserve("rejected", request), 1, 1, 0, "RESERVED");
        // Validation errors also must not claim their key.
        error(reserve("invalid-first", payload(101, 1, "0")), 400);
        success(reserve("invalid-first", payload(101, 1, "1")), 1, 1, 0, "RESERVED");
    }

    @Test
    void missingOrBlankIdempotencyKeyReturns400AndDoesNotMutate() throws Exception {
        JsonNode before = stock(101);
        for (String key : new String[]{null, "", "   "}) {
            error(reserve(key, payload(101, 1, "1")), 400);
            assertEquals(before, stock(101));
        }
    }

    @Test
    void allRejectedRequestsReturnSpecifiedApiError() throws Exception {
        JsonNode before = stock(101);
        error(reserve("malformed", "{"), 400);
        error(reserve("missing-field", "{\"partId\":101,\"quantity\":1}"), 400);
        error(reserve("negative", payload(101, 1, "-1")), 400);
        error(reserve("no-part", payload(99999, 1, "1")), 404);
        error(reserve("no-job", payload(101, 99999, "1")), 404);
        error(reserve("no-stock", payload(103, 1, "1")), 409);
        store.getAllJobs().get(0).setStatus(JobStatus.COMPLETED);
        error(reserve("completed", payload(101, 1, "1")), 409);
        error(http.perform(get("/api/parts/{id}/stock", 99999)).andReturn(), 404);
        assertEquals(before, stock(101));
    }

    // Feature 4: Last Updated Timestamp Tests

    @Test
    void allPartsHaveLastUpdatedTimestampAfterSeed() throws Exception {
        MvcResult result = http.perform(get("/api/parts")).andReturn();
        assertEquals(200, result.getResponse().getStatus());
        JsonNode parts = body(result);

        // All 3 parts should have lastUpdated timestamps
        for (int i = 0; i < 3; i++) {
            JsonNode part = parts.get(i);
            assertTrue(part.has("lastUpdated"), "Part " + part.path("partId").asLong() + " missing lastUpdated");
            String timestamp = part.path("lastUpdated").asText();
            assertFalse(timestamp.isBlank(), "Part " + part.path("partId").asLong() + " has blank lastUpdated");
            // Verify ISO 8601 format (basic validation)
            assertTrue(timestamp.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}.*"),
                    "Timestamp not in ISO 8601 format: " + timestamp);
        }
    }

    @Test
    void lastUpdatedIsUpdatedAfterSuccessfulReservation() throws Exception {
        // Get initial timestamp
        JsonNode before = stock(101);
        String timestampBefore = before.path("lastUpdated").asText();
        assertFalse(timestampBefore.isBlank(), "Initial timestamp should not be blank");

        // Wait a moment to ensure timestamp difference
        Thread.sleep(1100);

        // Create reservation
        success(reserve("timestamp-update", payload(101, 1, "2")), 2, 2, 0, "RESERVED");

        // Check timestamp updated
        JsonNode after = stock(101);
        String timestampAfter = after.path("lastUpdated").asText();
        assertFalse(timestampAfter.isBlank(), "Updated timestamp should not be blank");
        assertNotEquals(timestampBefore, timestampAfter, "Timestamp should be updated after reservation");

        // Verify timestamp is more recent (lexicographic comparison works for ISO 8601)
        assertTrue(timestampAfter.compareTo(timestampBefore) > 0,
                "Updated timestamp should be after initial timestamp");
    }

    @Test
    void otherPartsTimestampsUnchangedAfterReservation() throws Exception {
        // Get initial timestamps for all parts
        JsonNode part101Before = stock(101);
        JsonNode part102Before = stock(102);
        String timestamp101Before = part101Before.path("lastUpdated").asText();
        String timestamp102Before = part102Before.path("lastUpdated").asText();

        Thread.sleep(1100);

        // Reserve from Part 101
        success(reserve("single-part", payload(101, 1, "2")), 2, 2, 0, "RESERVED");

        // Part 101 timestamp should change
        JsonNode part101After = stock(101);
        String timestamp101After = part101After.path("lastUpdated").asText();
        assertNotEquals(timestamp101Before, timestamp101After, "Part 101 timestamp should change");

        // Part 102 timestamp should NOT change
        JsonNode part102After = stock(102);
        String timestamp102After = part102After.path("lastUpdated").asText();
        assertEquals(timestamp102Before, timestamp102After, "Part 102 timestamp should remain unchanged");
    }

    @Test
    void batchReservationUpdatesAllAffectedPartsTimestamps() throws Exception {
        // Get initial timestamps
        JsonNode part101Before = stock(101);
        JsonNode part102Before = stock(102);
        String timestamp101Before = part101Before.path("lastUpdated").asText();
        String timestamp102Before = part102Before.path("lastUpdated").asText();

        Thread.sleep(1100);

        // Create batch reservation for parts 101 and 102
        String batchPayload = "{\"jobId\":1,\"items\":[" +
                "{\"partId\":101,\"quantity\":2}," +
                "{\"partId\":102,\"quantity\":1}" +
                "]}";

        MvcResult result = http.perform(
                post("/api/reservations/batch")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(batchPayload)
                        .header("Idempotency-Key", "batch-timestamp-test")
        ).andReturn();

        assertEquals(201, result.getResponse().getStatus());

        // Both parts should have updated timestamps
        JsonNode part101After = stock(101);
        JsonNode part102After = stock(102);
        String timestamp101After = part101After.path("lastUpdated").asText();
        String timestamp102After = part102After.path("lastUpdated").asText();

        assertNotEquals(timestamp101Before, timestamp101After, "Part 101 timestamp should be updated");
        assertNotEquals(timestamp102Before, timestamp102After, "Part 102 timestamp should be updated");

        // Both timestamps should be equal (same batch operation)
        assertEquals(timestamp101After, timestamp102After,
                "Parts in same batch should have identical timestamps");
    }

    @Test
    void failedReservationDoesNotUpdateTimestamp() throws Exception {
        // Get initial timestamp
        JsonNode before = stock(102);
        String timestampBefore = before.path("lastUpdated").asText();

        Thread.sleep(1100);

        // Attempt reservation with insufficient stock (Part 102 has only 3 on hand)
        error(reserve("insufficient-no-timestamp", payload(102, 1, "5")), 409);

        // Timestamp should remain unchanged
        JsonNode after = stock(102);
        String timestampAfter = after.path("lastUpdated").asText();
        assertEquals(timestampBefore, timestampAfter,
                "Timestamp should not change for failed reservation");
    }

    @Test
    void idempotentRetryDoesNotUpdateTimestamp() throws Exception {
        // Create initial reservation
        success(reserve("idempotent-timestamp", payload(101, 1, "2")), 2, 2, 0, "RESERVED");

        // Get timestamp after first reservation
        JsonNode after = stock(101);
        String timestampAfter = after.path("lastUpdated").asText();

        Thread.sleep(1100);

        // Retry with same key (idempotent replay)
        MvcResult retry = reserve("idempotent-timestamp", payload(101, 1, "2"));
        success(retry, 2, 2, 0, "RESERVED");

        // Timestamp should remain unchanged (idempotent replay)
        JsonNode afterRetry = stock(101);
        String timestampAfterRetry = afterRetry.path("lastUpdated").asText();
        assertEquals(timestampAfter, timestampAfterRetry,
                "Timestamp should not change on idempotent retry");
    }

    @Test
    void singlePartStockApiIncludesLastUpdated() throws Exception {
        JsonNode s = stock(101);
        assertTrue(s.has("lastUpdated"), "Stock response should include lastUpdated");
        String timestamp = s.path("lastUpdated").asText();
        assertFalse(timestamp.isBlank(), "lastUpdated should not be blank");
        // Verify ISO 8601 format
        assertTrue(timestamp.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}.*"),
                "Timestamp not in ISO 8601 format: " + timestamp);
    }

    @Test
    void allPartsStockApiIncludesLastUpdated() throws Exception {
        MvcResult result = http.perform(get("/api/parts")).andReturn();
        assertEquals(200, result.getResponse().getStatus());
        JsonNode parts = body(result);

        for (int i = 0; i < parts.size(); i++) {
            JsonNode part = parts.get(i);
            assertTrue(part.has("lastUpdated"),
                    "Part " + part.path("partId").asLong() + " should include lastUpdated");
            String timestamp = part.path("lastUpdated").asText();
            assertFalse(timestamp.isBlank(),
                    "Part " + part.path("partId").asLong() + " lastUpdated should not be blank");
            assertTrue(timestamp.matches("\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}.*"),
                    "Timestamp not in ISO 8601 format: " + timestamp);
        }
    }
}
