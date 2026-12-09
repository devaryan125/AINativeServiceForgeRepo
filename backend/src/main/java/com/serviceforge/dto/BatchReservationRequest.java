package com.serviceforge.dto;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public record BatchReservationRequest(Long jobId, List<Item> items, String notes) {
    public BatchReservationRequest {
        // Keep null items for the existing request validation.
        items = items == null ? null : Collections.unmodifiableList(new ArrayList<>(items));
    }

    public record Item(Long partId, BigDecimal quantity) {}
}
