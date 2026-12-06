package com.serviceforge.dto;

public record DispatchPart(Long partId, String sku, String name, int onHand, int reserved, int available) {
}
