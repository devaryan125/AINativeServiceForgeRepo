package com.serviceforge.dto;

public record StockSummary(Long partId, int onHand, int reserved, int available) {
}
