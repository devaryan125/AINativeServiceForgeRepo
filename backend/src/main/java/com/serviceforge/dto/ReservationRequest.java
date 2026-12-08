package com.serviceforge.dto;

import java.math.BigDecimal;

public record ReservationRequest(Long partId, Long jobId, BigDecimal quantity, String notes) {
    public ReservationRequest(Long partId, Long jobId, BigDecimal quantity) {
        this(partId, jobId, quantity, null);
    }
}
