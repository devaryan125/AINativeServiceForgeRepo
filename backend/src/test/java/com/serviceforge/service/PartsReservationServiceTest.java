package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.StockSummary;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class PartsReservationServiceTest {
    private MockDataStore mockDataStore;
    private PartsReservationService service;

    @BeforeEach
    void setUp() {
        mockDataStore = new MockDataStore();
        mockDataStore.seed(); // Seed the data store!
        service = new PartsReservationService(mockDataStore);
    }

    @Test
    void getLowStockParts_withThreshold5_filtersCorrectly() {
        // Given: Default seeded parts
        // Part 101: 10 on-hand, 0 reserved → 10 available
        // Part 102: 3 on-hand, 0 reserved → 3 available
        // Part 103: 0 on-hand, 0 reserved → 0 available

        // When: Query with threshold 5
        List<StockSummary> result = service.getLowStockParts(5);

        // Then: Should return parts 102 (3) and 103 (0)
        assertEquals(2, result.size());
        assertEquals(102L, result.get(0).partId());
        assertEquals(3, result.get(0).available());
        assertEquals(103L, result.get(1).partId());
        assertEquals(0, result.get(1).available());
    }

    @Test
    void getLowStockParts_withHighThreshold_returnsAllParts() {
        // Given: Default seeded parts with max available = 10

        // When: Query with threshold 100
        List<StockSummary> result = service.getLowStockParts(100);

        // Then: Should return all 3 parts
        assertEquals(3, result.size());
    }

    @Test
    void getLowStockParts_withThreshold1_returnsOnlyZeroStock() {
        // Given: Default seeded parts

        // When: Query with threshold 1
        List<StockSummary> result = service.getLowStockParts(1);

        // Then: Should return only part 103 (available = 0)
        assertEquals(1, result.size());
        assertEquals(103L, result.get(0).partId());
        assertEquals(0, result.get(0).available());
    }

    @Test
    void getLowStockParts_resultsAreSortedByPartId() {
        // Given: Default seeded parts

        // When: Query with threshold that returns multiple parts
        List<StockSummary> result = service.getLowStockParts(100);

        // Then: Results should be sorted by partId ascending
        assertEquals(101L, result.get(0).partId());
        assertEquals(102L, result.get(1).partId());
        assertEquals(103L, result.get(2).partId());
    }

    @Test
    void getLowStockParts_emptyResult_whenNoMatches() {
        // Given: Default seeded parts with min available = 0

        // When: Query with threshold 0 (although invalid in controller, service allows it)
        List<StockSummary> result = service.getLowStockParts(0);

        // Then: Should return empty list
        assertTrue(result.isEmpty());
    }

    @Test
    void getLowStockParts_usesCurrentAvailableCalculation() {
        // Given: Part with reservation
        // Reserve 2 units from part 101 (10 on-hand → 8 available)
        ReservationRequest request = new ReservationRequest(101L, 1L, new BigDecimal("2"));
        mockDataStore.reserve("test-reservation", request);

        // When: Query with threshold 10
        List<StockSummary> result = service.getLowStockParts(10);

        // Then: Part 101 should now appear (8 < 10)
        assertTrue(result.stream().anyMatch(s -> s.partId() == 101L));

        StockSummary part101 = result.stream()
            .filter(s -> s.partId() == 101L)
            .findFirst()
            .orElseThrow();

        assertEquals(8, part101.available());
        assertEquals(10, part101.onHand());
        assertEquals(2, part101.reserved());
    }
}
