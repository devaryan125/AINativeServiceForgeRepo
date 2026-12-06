package com.serviceforge.controller;

import com.serviceforge.dto.ApiError;
import com.serviceforge.dto.DispatchAvailability;
import com.serviceforge.dto.DispatchJob;
import com.serviceforge.dto.DispatchPart;
import com.serviceforge.dto.DispatchPolicy;
import com.serviceforge.dto.DispatchTechnician;
import com.serviceforge.service.DispatchService;
import com.serviceforge.service.TechnicianAvailabilityService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import java.util.List;
import java.util.NoSuchElementException;

@RestController
@RequestMapping("/api/dispatch")
public class DispatchController {
    private final DispatchService service;
    private final TechnicianAvailabilityService availabilityService;

    public DispatchController(DispatchService service, TechnicianAvailabilityService availabilityService) {
        this.service = service;
        this.availabilityService = availabilityService;
    }

    @GetMapping("/technicians")
    public ResponseEntity<List<DispatchTechnician>> technicians() {
        return ResponseEntity.ok(service.technicians());
    }

    @GetMapping("/parts")
    public ResponseEntity<List<DispatchPart>> parts() {
        return ResponseEntity.ok(service.parts());
    }

    @GetMapping("/jobs")
    public ResponseEntity<List<DispatchJob>> jobs() {
        return ResponseEntity.ok(service.jobs());
    }

    @GetMapping("/policy")
    public ResponseEntity<DispatchPolicy> policy() {
        return ResponseEntity.ok(service.policy());
    }

    @GetMapping("/jobs/{jobId}/availability/{technicianId}")
    public ResponseEntity<DispatchAvailability> availability(@PathVariable Long jobId,
                                                             @PathVariable Long technicianId) {
        return ResponseEntity.ok(availabilityService.getDispatchAvailability(jobId, technicianId));
    }

    @ExceptionHandler(NoSuchElementException.class)
    public ResponseEntity<ApiError> notFound(NoSuchElementException exception) {
        return ResponseEntity.status(404).body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalid(IllegalArgumentException exception) {
        return ResponseEntity.badRequest().body(new ApiError(exception.getMessage()));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiError> malformed(MethodArgumentTypeMismatchException exception) {
        return ResponseEntity.badRequest().body(new ApiError("Invalid request"));
    }

    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<ApiError> conflict(IllegalStateException exception) {
        return ResponseEntity.status(409).body(new ApiError(exception.getMessage()));
    }
}
