package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.BatchReservationRequest;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.ReservationResponse;
import com.serviceforge.dto.StockSummary;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Set;

@Service
public class PartsReservationService {
    private static final int LOW_STOCK_THRESHOLD = 5;
    // Critical parts requiring prioritized restocking (Feature 6)
    private static final Set<Long> CRITICAL_PART_IDS = Set.of(101L, 103L);
    private final MockDataStore dataStore;

    public PartsReservationService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public StockSummary getStock(Long partId) {
        return dataStore.getStock(partId);
    }

    public List<StockSummary> getAllStock() {
        return dataStore.getAllStock();
    }

    public List<StockSummary> getLowStock() {
        return getAllStock().stream()
                .filter(stock -> stock.available() < LOW_STOCK_THRESHOLD)
                .toList();
    }

    public List<StockSummary> getCriticalLowStock() {
        return getAllStock().stream()
                .filter(stock -> CRITICAL_PART_IDS.contains(stock.partId()) && stock.available() < LOW_STOCK_THRESHOLD)
                .toList();
    }

    public ReservationResponse reserve(String key, ReservationRequest request) {
        return dataStore.reserve(key, request);
    }

    public List<ReservationResponse> reserveBatch(String key, BatchReservationRequest request) {
        return dataStore.reserveBatch(key, request);
    }
}
