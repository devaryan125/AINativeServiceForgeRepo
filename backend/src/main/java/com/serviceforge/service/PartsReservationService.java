package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.BatchReservationRequest;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.ReservationResponse;
import com.serviceforge.dto.StockSummary;
import org.springframework.stereotype.Service;

import java.util.List;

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
}
