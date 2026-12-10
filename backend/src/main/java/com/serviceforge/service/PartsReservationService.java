package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.BatchReservationRequest;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.ReservationResponse;
import com.serviceforge.dto.StockSummary;
import org.springframework.stereotype.Service;

import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

@Service
public class PartsReservationService {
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

    public ReservationResponse reserve(String key, ReservationRequest request) {
        return dataStore.reserve(key, request);
    }

    public List<ReservationResponse> reserveBatch(String key, BatchReservationRequest request) {
        return dataStore.reserveBatch(key, request);
    }

    /**
     * Returns parts whose available stock is below the specified threshold.
     * 
     * @param threshold the minimum stock level (exclusive); parts with available < threshold are returned
     * @return list of parts matching the filter, sorted by partId ascending
     */
    public List<StockSummary> getLowStockParts(int threshold) {
        return dataStore.getAllStock().stream()
            .filter(summary -> summary.available() < threshold)
            .sorted(Comparator.comparingLong(StockSummary::partId))
            .collect(Collectors.toList());
    }
}
