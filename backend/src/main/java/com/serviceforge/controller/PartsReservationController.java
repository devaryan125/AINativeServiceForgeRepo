package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.StockSummary;
import com.serviceforge.service.PartsReservationService;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.util.NoSuchElementException;
import java.util.List;

@RestController
public class PartsReservationController {
    private final PartsReservationService reservationService;

    public PartsReservationController(PartsReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @GetMapping("/api/parts")
    public ResponseEntity<List<StockSummary>> getAllStock() {
        return ResponseEntity.ok(reservationService.getAllStock());
    }

    @GetMapping("/api/parts/{partId}/stock")
    public ResponseEntity<?> getStock(@PathVariable Long partId) {
        return ResponseEntity.ok(reservationService.getStock(partId));
    }

    @PostMapping("/api/reservations")
    public ResponseEntity<?> reserve(
            @RequestHeader(value = "Idempotency-Key", required = false) String key,
            @RequestBody ReservationRequest request) {
        return ResponseEntity.status(201).body(reservationService.reserve(key, request));
    }

    @ExceptionHandler(NoSuchElementException.class)
    public ResponseEntity<ApiError> notFound(NoSuchElementException exception) {
        return ResponseEntity.status(404).body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalid(IllegalArgumentException exception) {
        return ResponseEntity.badRequest().body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<ApiError> conflict(IllegalStateException exception) {
        return ResponseEntity.status(409).body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
            MethodArgumentNotValidException.class})
    public ResponseEntity<ApiError> malformed(Exception exception) {
        return ResponseEntity.badRequest().body(new ApiError("Invalid request"));
    }
}
