package com.serviceforge.data;

import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Technician;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.ReservationResponse;
import com.serviceforge.dto.StockSummary;
import com.serviceforge.dto.DispatchJob;
import com.serviceforge.dto.DispatchPart;
import com.serviceforge.dto.DispatchTechnician;
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import java.util.Map;
import java.util.HashMap;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;

/**
 * In-memory mock data store. There is no real database in this repo (see AGENTS.md) —
 * everything here resets on restart, which is expected for a training boilerplate.
 */
@Component
public class MockDataStore {

    private final List<Technician> technicians = new ArrayList<>();
    private final List<Job> jobs = new ArrayList<>();
    private final AtomicLong jobIdSequence = new AtomicLong(1);
    private final Map<Long, Integer> partStock = new HashMap<>();
    private final Map<String, AcceptedReservation> acceptedReservations = new HashMap<>();
    private final Map<Long, List<String>> technicianSkills = new HashMap<>();
    private final Map<Long, String> jobSkills = new HashMap<>();
    private final Map<Long, PartInfo> partInfo = new HashMap<>();

    private record PartInfo(String sku, String name) {}

    private record AcceptedReservation(Long partId, Long jobId, int requestedQuantity, int reservedQuantity) {
        ReservationResponse response() {
            int unfilled = requestedQuantity - reservedQuantity;
            return new ReservationResponse(partId, jobId, requestedQuantity, reservedQuantity, unfilled,
                    unfilled == 0 ? "RESERVED" : "PARTIALLY_RESERVED");
        }
    }

    @PostConstruct
    public void seed() {
        partStock.put(101L, 10);
        partStock.put(102L, 3);
        partStock.put(103L, 0);
        partInfo.put(101L, new PartInfo("SF-101", "Sample compressor clutch"));
        partInfo.put(102L, new PartInfo("SF-102", "Sample HVAC filter"));
        partInfo.put(103L, new PartInfo("SF-103", "Sample electrical relay"));
        technicians.add(new Technician(1L, "Jordan Reyes", "North"));
        technicians.add(new Technician(2L, "Priya Nair", "South"));
        technicians.add(new Technician(3L, "Sam Okafor", "East"));
        technicianSkills.put(1L, List.of("HVAC", "Electrical"));
        technicianSkills.put(2L, List.of("Plumbing", "HVAC"));
        technicianSkills.put(3L, List.of("Electrical", "Appliance"));

        // Seed a couple of non-overlapping jobs so the calendar isn't empty on first run.
        jobs.add(new Job(nextJobId(), 1L, "Acme Corp",
                LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(11).withMinute(0).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));
        jobs.add(new Job(nextJobId(), 1L, "Northwind Traders",
                LocalDateTime.now().withHour(14).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(15).withMinute(30).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));
        jobs.add(new Job(nextJobId(), 2L, "Globex", LocalDateTime.now().withHour(10).withMinute(0).withSecond(0).withNano(0),
                LocalDateTime.now().withHour(12).withMinute(0).withSecond(0).withNano(0),
                JobStatus.SCHEDULED));
        jobSkills.put(1L, "HVAC");
        jobSkills.put(2L, "HVAC");
        jobSkills.put(3L, "Plumbing");
    }

    public List<Technician> getAllTechnicians() {
        return Collections.unmodifiableList(technicians);
    }

    public Optional<Technician> findTechnician(Long id) {
        return technicians.stream().filter(t -> t.getId().equals(id)).findFirst();
    }

    public synchronized List<Job> getJobsForTechnician(Long technicianId) {
        return jobs.stream()
                .filter(j -> j.getTechnicianId().equals(technicianId))
                .collect(Collectors.toList());
    }

    public synchronized List<Job> getAllJobs() {
        return List.copyOf(jobs);
    }

    public synchronized Job save(Job job) {
        jobs.add(job);
        return job;
    }

    public Long nextJobId() {
        return jobIdSequence.getAndIncrement();
    }

    public synchronized StockSummary getStock(Long partId) {
        Integer onHand = partStock.get(partId);
        if (onHand == null) {
            throw new NoSuchElementException("No part with id " + partId);
        }
        int reserved = acceptedReservations.values().stream()
                .filter(reservation -> reservation.partId().equals(partId))
                .mapToInt(AcceptedReservation::reservedQuantity).sum();
        return new StockSummary(partId, onHand, reserved, onHand - reserved);
    }

    public synchronized List<StockSummary> getAllStock() {
        return partStock.keySet().stream()
                .sorted()
                .map(this::getStock)
                .toList();
    }

    public synchronized ReservationResponse reserve(String key, ReservationRequest request) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Idempotency-Key is required");
        }
        AcceptedReservation previous = acceptedReservations.get(key);
        if (previous != null) {
            if (request != null && Objects.equals(previous.partId(), request.partId())
                    && Objects.equals(previous.jobId(), request.jobId())
                    && request.quantity() != null
                    && request.quantity().compareTo(java.math.BigDecimal.valueOf(previous.requestedQuantity())) == 0) {
                return previous.response();
            }
            throw new IllegalStateException("Idempotency-Key was already used for a different request");
        }
        if (request == null || request.partId() == null || request.jobId() == null || request.quantity() == null) {
            throw new IllegalArgumentException("Part, job and quantity are required");
        }
        int quantity;
        try {
            quantity = request.quantity().intValueExact();
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException("Quantity must be a positive whole number", exception);
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be a positive whole number");
        }
        StockSummary stock = getStock(request.partId());
        Job job = jobs.stream().filter(item -> item.getId().equals(request.jobId())).findFirst()
                .orElseThrow(() -> new NoSuchElementException("No job with id " + request.jobId()));
        if (job.getStatus() != JobStatus.SCHEDULED) {
            throw new IllegalStateException("Job is not scheduled");
        }
        if (stock.available() < quantity) {
            throw new IllegalStateException("Insufficient stock: requested " + quantity
                    + ", available " + stock.available());
        }
        AcceptedReservation reservation = new AcceptedReservation(request.partId(), request.jobId(), quantity, quantity);
        ReservationResponse response = reservation.response();
        acceptedReservations.put(key, reservation);
        return response;
    }

    public synchronized List<DispatchTechnician> getDispatchTechnicians() {
        return technicians.stream()
                .map(technician -> {
                    List<String> skills = technicianSkills.get(technician.getId());
                    if (skills == null) {
                        throw new IllegalStateException("Missing dispatch skills for technician " + technician.getId());
                    }
                    return new DispatchTechnician(technician.getId(), technician.getName(), skills);
                })
                .toList();
    }

    public synchronized List<DispatchPart> getDispatchParts() {
        return partStock.keySet().stream().sorted().map(id -> {
            PartInfo info = partInfo.get(id);
            if (info == null) {
                throw new IllegalStateException("Missing dispatch metadata for part " + id);
            }
            StockSummary stock = getStock(id);
            return new DispatchPart(id, info.sku(), info.name(), stock.onHand(), stock.reserved(), stock.available());
        }).toList();
    }

    public synchronized List<DispatchJob> getDispatchJobs() {
        return jobs.stream().map(job -> {
            Map<Long, Integer> quantities = new HashMap<>();
            acceptedReservations.values().stream().filter(item -> item.jobId().equals(job.getId()))
                    .forEach(item -> quantities.merge(item.partId(), item.reservedQuantity(), Integer::sum));
            List<DispatchJob.ReservedPart> reservations = quantities.entrySet().stream()
                    .sorted(Map.Entry.comparingByKey())
                    .map(entry -> {
                        PartInfo info = partInfo.get(entry.getKey());
                        if (info == null) {
                            throw new IllegalStateException("Missing dispatch metadata for part " + entry.getKey());
                        }
                        return new DispatchJob.ReservedPart(entry.getKey(), info.sku(), entry.getValue());
                    }).toList();
            return new DispatchJob(job.getId(), job.getTechnicianId(), job.getCustomerName(),
                    jobSkills.get(job.getId()), job.getStartTime(), job.getEndTime(), job.getStatus(), reservations);
        }).toList();
    }
}
