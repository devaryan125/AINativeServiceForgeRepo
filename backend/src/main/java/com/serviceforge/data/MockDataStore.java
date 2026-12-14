package com.serviceforge.data;

import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Technician;
import com.serviceforge.dto.ReservationRequest;
import com.serviceforge.dto.ReservationResponse;
import com.serviceforge.dto.BatchReservationRequest;
import com.serviceforge.dto.StockSummary;
import com.serviceforge.dto.DispatchJob;
import com.serviceforge.dto.DispatchPart;
import com.serviceforge.dto.DispatchTechnician;
import jakarta.annotation.PostConstruct;
import com.serviceforge.service.LocalReservationCritic;
import com.serviceforge.service.ReservationCritic;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;
import java.util.Map;
import java.util.HashMap;
import java.util.HashSet;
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
    private final Map<String, AcceptedRequest> acceptedReservations = new HashMap<>();
    private final ReservationCritic reservationCritic;
    private final Map<Long, List<String>> technicianSkills = new HashMap<>();
    private final Map<Long, String> jobSkills = new HashMap<>();
    private final Map<Long, PartInfo> partInfo = new HashMap<>();

    private record PartInfo(String sku, String name, LocalDateTime lastUpdated) {}

    public MockDataStore() {
        this(new LocalReservationCritic());
    }

    @Autowired
    public MockDataStore(ReservationCritic reservationCritic) {
        this.reservationCritic = Objects.requireNonNull(reservationCritic);
    }

    private record AcceptedReservation(Long partId, Long jobId, int requestedQuantity, int reservedQuantity) {
        ReservationResponse response() {
            int unfilled = requestedQuantity - reservedQuantity;
            return new ReservationResponse(partId, jobId, requestedQuantity, reservedQuantity, unfilled,
                    unfilled == 0 ? "RESERVED" : "PARTIALLY_RESERVED");
        }
    }

    private record AcceptedRequest(boolean batch, List<AcceptedReservation> reservations) {
        AcceptedRequest {
            reservations = List.copyOf(reservations);
        }

        List<ReservationResponse> responses() {
            return reservations.stream().map(AcceptedReservation::response).toList();
        }
    }

    @PostConstruct
    public void seed() {
        LocalDateTime seedTime = LocalDateTime.now();
        partStock.put(101L, 10);
        partStock.put(102L, 3);
        partStock.put(103L, 0);
        partInfo.put(101L, new PartInfo("SF-101", "Sample compressor clutch", seedTime));
        partInfo.put(102L, new PartInfo("SF-102", "Sample HVAC filter", seedTime));
        partInfo.put(103L, new PartInfo("SF-103", "Sample electrical relay", seedTime));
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

    public synchronized LocalDateTime getPartLastUpdated(Long partId) {
        PartInfo info = partInfo.get(partId);
        if (info == null) {
            throw new NoSuchElementException("No part with id " + partId);
        }
        return info.lastUpdated();
    }

    public synchronized StockSummary getStock(Long partId) {
        Integer onHand = partStock.get(partId);
        if (onHand == null) {
            throw new NoSuchElementException("No part with id " + partId);
        }
        int reserved = acceptedReservations.values().stream()
                .flatMap(accepted -> accepted.reservations().stream())
                .filter(reservation -> reservation.partId().equals(partId))
                .mapToInt(AcceptedReservation::reservedQuantity).sum();
        LocalDateTime lastUpdated = getPartLastUpdated(partId);
        return new StockSummary(partId, onHand, reserved, onHand - reserved, lastUpdated);
    }

    public synchronized List<StockSummary> getAllStock() {
        return partStock.keySet().stream()
                .sorted()
                .map(this::getStock)
                .toList();
    }

    public synchronized ReservationResponse reserve(String key, ReservationRequest request) {
        requireKey(key);
        AcceptedRequest previous = acceptedReservations.get(key);
        if (previous != null) {
            if (!previous.batch() && request != null
                    && matches(previous.reservations().get(0), request.jobId(), request.partId(), request.quantity())) {
                return previous.responses().get(0);
            }
            throw keyConflict();
        }
        if (request == null || request.partId() == null || request.jobId() == null || request.quantity() == null) {
            throw new IllegalArgumentException("Part, job and quantity are required");
        }
        int quantity = quantity(request.quantity());
        StockSummary stock = getStock(request.partId());
        Job job = scheduledJob(request.jobId());
        requireStock(stock, quantity);
        AcceptedReservation reservation = new AcceptedReservation(request.partId(), request.jobId(), quantity, quantity);
        AcceptedRequest accepted = new AcceptedRequest(false, List.of(reservation));
        ReservationResponse response = accepted.responses().get(0);
        approve(job, List.of(criticItem(stock, quantity)));
        acceptedReservations.put(key, accepted);
        // Update lastUpdated timestamp for the part
        PartInfo info = partInfo.get(request.partId());
        if (info != null) {
            partInfo.put(request.partId(), new PartInfo(info.sku(), info.name(), LocalDateTime.now()));
        }
        return response;
    }

    public synchronized List<ReservationResponse> reserveBatch(String key, BatchReservationRequest request) {
        requireKey(key);
        AcceptedRequest previous = acceptedReservations.get(key);
        if (previous != null) {
            if (previous.batch() && matchesBatch(previous, request)) {
                return previous.responses();
            }
            throw keyConflict();
        }
        if (request == null || request.jobId() == null || request.items() == null || request.items().isEmpty()) {
            throw new IllegalArgumentException("Job and at least one item are required");
        }
        var seen = new HashSet<Long>();
        var quantities = new ArrayList<Integer>();
        for (BatchReservationRequest.Item item : request.items()) {
            if (item == null || item.partId() == null || item.quantity() == null) {
                throw new IllegalArgumentException("Part and quantity are required");
            }
            if (!seen.add(item.partId())) {
                throw new IllegalArgumentException("Duplicate part");
            }
            quantities.add(quantity(item.quantity()));
        }
        Job job = scheduledJob(request.jobId());
        var staged = new ArrayList<AcceptedReservation>();
        var criticItems = new ArrayList<ReservationCritic.Item>();
        for (int i = 0; i < request.items().size(); i++) {
            var item = request.items().get(i);
            int amount = quantities.get(i);
            StockSummary stock = getStock(item.partId());
            requireStock(stock, amount);
            staged.add(new AcceptedReservation(item.partId(), request.jobId(), amount, amount));
            criticItems.add(criticItem(stock, amount));
        }
        AcceptedRequest accepted = new AcceptedRequest(true, staged);
        List<ReservationResponse> responses = accepted.responses();
        approve(job, criticItems);
        // A single map entry contains both the accepted key and every reservation.
        // Nothing staged above is visible to stock or dispatch readers.
        acceptedReservations.put(key, accepted);
        // Update lastUpdated timestamp for all affected parts
        LocalDateTime updateTime = LocalDateTime.now();
        for (AcceptedReservation res : staged) {
            PartInfo info = partInfo.get(res.partId());
            if (info != null) {
                partInfo.put(res.partId(), new PartInfo(info.sku(), info.name(), updateTime));
            }
        }
        return responses;
    }

    private static void requireKey(String key) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Idempotency-Key is required");
        }
    }

    private static IllegalStateException keyConflict() {
        return new IllegalStateException("Idempotency-Key was already used for a different request");
    }

    private static boolean matches(AcceptedReservation accepted, Long jobId, Long partId, BigDecimal quantity) {
        return Objects.equals(accepted.jobId(), jobId) && Objects.equals(accepted.partId(), partId)
                && quantity != null && quantity.compareTo(BigDecimal.valueOf(accepted.requestedQuantity())) == 0;
    }

    private static boolean matchesBatch(AcceptedRequest accepted, BatchReservationRequest request) {
        if (request == null || request.items() == null || request.items().size() != accepted.reservations().size()) {
            return false;
        }
        for (int i = 0; i < request.items().size(); i++) {
            var item = request.items().get(i);
            if (item == null || !matches(accepted.reservations().get(i), request.jobId(), item.partId(), item.quantity())) {
                return false;
            }
        }
        return true;
    }

    private static int quantity(BigDecimal value) {
        if (value == null) {
            throw new IllegalArgumentException("Quantity must be a positive whole number");
        }
        try {
            int result = value.intValueExact();
            if (result > 0) {
                return result;
            }
        } catch (ArithmeticException exception) {
            throw new IllegalArgumentException("Quantity must be a positive whole number", exception);
        }
        throw new IllegalArgumentException("Quantity must be a positive whole number");
    }

    private Job scheduledJob(Long jobId) {
        Job job = jobs.stream().filter(item -> item.getId().equals(jobId)).findFirst()
                .orElseThrow(() -> new NoSuchElementException("No job with id " + jobId));
        if (job.getStatus() != JobStatus.SCHEDULED) {
            throw new IllegalStateException("Job is not scheduled");
        }
        return job;
    }

    private static void requireStock(StockSummary stock, int quantity) {
        if (stock.available() < quantity) {
            throw new IllegalStateException("Insufficient stock: requested " + quantity
                    + ", available " + stock.available());
        }
    }

    private static ReservationCritic.Item criticItem(StockSummary stock, int quantity) {
        return new ReservationCritic.Item(stock.partId(), quantity, stock.onHand(), stock.reserved());
    }

    private void approve(Job job, List<ReservationCritic.Item> items) {
        boolean approved = reservationCritic.approve(new ReservationCritic.Proposal(job.getStatus(), items));
        if (!approved) {
            throw new IllegalStateException("Reservation critic rejected the request");
        }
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
            acceptedReservations.values().stream().flatMap(accepted -> accepted.reservations().stream())
                    .filter(item -> item.jobId().equals(job.getId()))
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
