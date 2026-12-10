package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.BatchReservationRequest;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.StockSummary;
import com.serviceforge.service.CriticUnavailableException;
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
import org.springframework.web.bind.annotation.RequestParam;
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

    /**
     * Returns parts whose available stock is below the specified threshold.
     * 
     * @param threshold minimum stock level (exclusive); must be a positive integer
     * @return list of parts with available < threshold, sorted by partId
     */
    @GetMapping("/api/parts/low-stock")
    public ResponseEntity<?> getLowStockParts(
            @RequestParam(required = false) Integer threshold) {
        // Validation: threshold is required
        if (threshold == null) {
            return ResponseEntity.badRequest()
                .body(new ApiError("Threshold parameter is required"));
        }

        // Validation: threshold must be positive
        if (threshold <= 0) {
            return ResponseEntity.badRequest()
                .body(new ApiError("Threshold must be a positive integer"));
        }

        // Business logic
        List<StockSummary> lowStockParts = reservationService.getLowStockParts(threshold);

        return ResponseEntity.ok(lowStockParts);
    }

    @PostMapping("/api/reservations")
    public ResponseEntity<?> reserve(
            @RequestHeader(value = "Idempotency-Key", required = false) String key,
            @RequestBody ReservationRequest request) {
        return ResponseEntity.status(201).body(reservationService.reserve(key, request));
    }

    @PostMapping("/api/reservations/batch")
    public ResponseEntity<?> reserveBatch(
            @RequestHeader(value = "Idempotency-Key", required = false) String key,
            @RequestBody BatchReservationRequest request) {
        return ResponseEntity.status(201).body(reservationService.reserveBatch(key, request));
    }

    @ExceptionHandler(CriticUnavailableException.class)
    public ResponseEntity<ApiError> criticUnavailable(CriticUnavailableException exception) {
        return ResponseEntity.status(503).body(new ApiError(exception.getMessage()));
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
