package com.serviceforge.dto;

import com.fasterxml.jackson.annotation.JsonFormat;

import java.time.LocalDateTime;

public record StockSummary(
        Long partId,
        int onHand,
        int reserved,
        int available,
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss")
        LocalDateTime lastUpdated
) {
}
