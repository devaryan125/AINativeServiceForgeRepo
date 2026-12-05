package com.serviceforge.dto;

import java.math.BigDecimal;

public record ReservationRequest(Long partId, Long jobId, BigDecimal quantity) {
}
