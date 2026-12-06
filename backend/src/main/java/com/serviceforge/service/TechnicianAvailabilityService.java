package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.DispatchAvailability;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import com.serviceforge.model.Technician;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.time.LocalDateTime;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;

/**
 * Feature 1 — Technician Availability Calendar.
 *
 * See pipeline/features/feature-1-technician-availability.md for the spec this was built against,
 * and pipeline/decisions/feature-1-decisions.md for the decisions referenced below.
 */
@Service
public class TechnicianAvailabilityService {

    /**
     * Decision (see pipeline/decisions/feature-1-decisions.md): every booked job reserves an
     * additional 45-minute travel buffer on top of its own start/end time, to account for the
     * technician getting to the next job. This is what actually limits how many jobs can be
     * scheduled for one technician in a day — anything reasoning about daily capacity needs
     * this number, not a guess.
     */
    public static final int TRAVEL_BUFFER_MINUTES = 45;

    private final MockDataStore dataStore;

    public TechnicianAvailabilityService(MockDataStore dataStore) {
        this.dataStore = dataStore;
    }

    public List<Technician> getAllTechnicians() {
        return dataStore.getAllTechnicians();
    }

    public Optional<Technician> findTechnician(Long technicianId) {
        return dataStore.findTechnician(technicianId);
    }

    public synchronized List<Job> getJobsForTechnician(Long technicianId) {
        return dataStore.getJobsForTechnician(technicianId);
    }

    public synchronized DispatchAvailability getDispatchAvailability(Long jobId, Long technicianId) {
        if (jobId == null || jobId <= 0 || technicianId == null || technicianId <= 0) {
            throw new IllegalArgumentException("Job and technician IDs must be positive");
        }
        Job job = dataStore.getAllJobs().stream()
                .filter(item -> item.getId().equals(jobId))
                .findFirst()
                .orElseThrow(() -> new NoSuchElementException("No job with id " + jobId));
        if (job.getStatus() != JobStatus.SCHEDULED) {
            throw new IllegalStateException("Job " + jobId + " is not scheduled");
        }
        if (job.getStartTime() == null || job.getEndTime() == null
                || !job.getStartTime().isBefore(job.getEndTime())) {
            throw new IllegalStateException("Job " + jobId + " has an invalid time window");
        }
        dataStore.findTechnician(technicianId)
                .orElseThrow(() -> new NoSuchElementException("No technician with id " + technicianId));
        List<Job> existingJobs = dataStore.getJobsForTechnician(technicianId).stream()
                .filter(existing -> !existing.getId().equals(jobId))
                .toList();
        for (Job existing : existingJobs) {
            if (existing.getStartTime() == null || existing.getEndTime() == null
                    || !existing.getStartTime().isBefore(existing.getEndTime())) {
                throw new IllegalStateException("Job " + existing.getId() + " has an invalid time window");
            }
        }
        List<Long> conflicts = existingJobs.stream()
                .filter(existing -> overlaps(existing, job.getStartTime(), job.getEndTime())
                        || insufficientTravelTime(existing, job.getStartTime(), job.getEndTime()))
                .map(Job::getId)
                .toList();
        return new DispatchAvailability(jobId, technicianId, conflicts);
    }

    /**
     * Books a new job, rejecting overlaps and insufficient travel time for that technician.
     */
    public synchronized Job bookJob(
            Long technicianId, String customerName, LocalDateTime startTime, LocalDateTime endTime) {
        if (startTime == null || endTime == null || !startTime.isBefore(endTime)) {
            throw new IllegalArgumentException("End time must be after start time");
        }

        Technician technician = dataStore.findTechnician(technicianId)
                .orElseThrow(() -> new IllegalArgumentException("No technician with id " + technicianId));

        List<Job> existingJobs = dataStore.getJobsForTechnician(technicianId);

        boolean hasConflict = existingJobs.stream()
                .anyMatch(existing -> overlaps(existing, startTime, endTime));

        if (hasConflict) {
            throw new IllegalStateException(
                    "Technician " + technician.getName() + " already has a job overlapping "
                            + startTime + " to " + endTime);
        }

        boolean hasInsufficientTravelTime = existingJobs.stream()
                .anyMatch(existing -> insufficientTravelTime(existing, startTime, endTime));
        if (hasInsufficientTravelTime) {
            throw new IllegalStateException(
                    "Technician " + technician.getName() + " requires at least "
                            + TRAVEL_BUFFER_MINUTES + " minutes between jobs for travel");
        }

        Job job = new Job(dataStore.nextJobId(), technicianId, customerName, startTime, endTime, JobStatus.SCHEDULED);
        return dataStore.save(job);
    }

    private boolean overlaps(Job existing, LocalDateTime startTime, LocalDateTime endTime) {
        return existing.getStartTime().isBefore(endTime) && existing.getEndTime().isAfter(startTime);
    }

    private boolean insufficientTravelTime(Job existing, LocalDateTime startTime, LocalDateTime endTime) {
        Duration gap = !startTime.isBefore(existing.getEndTime())
                ? Duration.between(existing.getEndTime(), startTime)
                : Duration.between(endTime, existing.getStartTime());
        return gap.compareTo(Duration.ofMinutes(TRAVEL_BUFFER_MINUTES)) < 0;
    }
}
