package com.serviceforge.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.serviceforge.data.MockDataStore;
import com.serviceforge.service.DispatchService;
import com.serviceforge.service.PartsReservationService;
import com.serviceforge.service.TechnicianAvailabilityService;
import com.serviceforge.model.JobStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

class DispatchControllerTest {
    private final ObjectMapper json = new ObjectMapper();
    private MockMvc http;
    private MockDataStore store;

    @BeforeEach
    void setUp() {
        store = new MockDataStore();
        store.seed();
        http = MockMvcBuilders.standaloneSetup(new DispatchController(new DispatchService(store),
                        new TechnicianAvailabilityService(store)),
                new PartsReservationController(new PartsReservationService(store))).build();
    }

    private MvcResult reserve(String path, String key, long partId, long jobId, int quantity) throws Exception {
        return http.perform(post(path).contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", key)
                .content("{\"partId\":" + partId + ",\"jobId\":" + jobId + ",\"quantity\":" + quantity + "}"))
                .andReturn();
    }

    private JsonNode read(MvcResult result) throws Exception {
        return json.readTree(result.getResponse().getContentAsString());
    }

    @Test
    void readsSampleMetadataAndJobReservations() throws Exception {
        JsonNode technicians = read(http.perform(get("/api/dispatch/technicians")).andReturn());
        assertEquals("HVAC", technicians.get(0).path("skills").get(0).asText());
        JsonNode parts = read(http.perform(get("/api/dispatch/parts")).andReturn());
        assertEquals("SF-101", parts.get(0).path("sku").asText());
        assertEquals(45, read(http.perform(get("/api/dispatch/policy")).andReturn())
                .path("travelBufferMinutes").asInt());
        assertEquals(201, reserve("/api/reservations", "read", 101, 1, 2).getResponse().getStatus());
        JsonNode jobs = read(http.perform(get("/api/dispatch/jobs")).andReturn());
        assertEquals("HVAC", jobs.get(0).path("requiredSkill").asText());
        assertEquals("SF-101", jobs.get(0).path("reservations").get(0).path("sku").asText());
        assertEquals(2, jobs.get(0).path("reservations").get(0).path("quantity").asInt());
    }

    @Test
    void dispatchReadsReflectFullOnlyReservationRejection() throws Exception {
        assertEquals(409, reserve("/api/reservations", "insufficient", 102, 1, 4).getResponse().getStatus());
        assertEquals(0, read(http.perform(get("/api/parts/102/stock")).andReturn()).path("reserved").asInt());
        JsonNode parts = read(http.perform(get("/api/dispatch/parts")).andReturn());
        assertEquals(3, parts.get(1).path("available").asInt());
        JsonNode jobs = read(http.perform(get("/api/dispatch/jobs")).andReturn());
        assertEquals(0, jobs.get(0).path("reservations").size());
    }

    @Test
    void availabilityEndpointIsReadOnlyAndReturnsErrors() throws Exception {
        int before = store.getAllJobs().size();
        MvcResult result = http.perform(get("/api/dispatch/jobs/1/availability/1")).andReturn();
        assertEquals(200, result.getResponse().getStatus());
        JsonNode availability = read(result);
        assertEquals(1, availability.path("jobId").asLong());
        assertEquals(1, availability.path("technicianId").asLong());
        assertTrue(availability.path("conflictingJobIds").isEmpty());
        assertEquals(before, store.getAllJobs().size());

        for (String path : new String[]{"/api/dispatch/jobs/999/availability/1",
                "/api/dispatch/jobs/1/availability/999"}) {
            MvcResult missing = http.perform(get(path)).andReturn();
            assertEquals(404, missing.getResponse().getStatus());
            assertFalse(read(missing).path("message").asText().isBlank());
        }
        for (String path : new String[]{"/api/dispatch/jobs/0/availability/1",
                "/api/dispatch/jobs/1/availability/invalid"}) {
            MvcResult invalid = http.perform(get(path)).andReturn();
            assertEquals(400, invalid.getResponse().getStatus());
            assertFalse(read(invalid).path("message").asText().isBlank());
        }
        store.getAllJobs().get(0).setStatus(JobStatus.COMPLETED);
        MvcResult ineligible = http.perform(get("/api/dispatch/jobs/1/availability/1")).andReturn();
        assertEquals(409, ineligible.getResponse().getStatus());
        assertFalse(read(ineligible).path("message").asText().isBlank());
    }
}
