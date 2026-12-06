package com.serviceforge.dto;

public record ReservationResponse(
        Long partId, Long jobId, int requestedQuantity, int reservedQuantity,
        int unfilledQuantity, String outcome) {
}
