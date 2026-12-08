package com.serviceforge.dto;

import java.math.BigDecimal;
import java.util.List;

public record BatchReservationRequest(Long jobId, List<Item> items, String notes) {
    public record Item(Long partId, BigDecimal quantity) {}
}
