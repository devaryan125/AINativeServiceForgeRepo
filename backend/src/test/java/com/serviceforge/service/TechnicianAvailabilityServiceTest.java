package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.model.Job;
import com.serviceforge.model.JobStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TechnicianAvailabilityServiceTest {

    private MockDataStore dataStore;
    private TechnicianAvailabilityService service;

    @BeforeEach
    void setUp() {
        dataStore = new MockDataStore();
        dataStore.seed();
        service = new TechnicianAvailabilityService(dataStore);
    }

    @Test
    void booksAJobForAnAvailableTechnician() {
        LocalDateTime start = LocalDateTime.now().withHour(16).withMinute(15).withSecond(0).withNano(0);
        LocalDateTime end = start.plusHours(1);

        Job job = service.bookJob(1L, "New Customer", start, end);

        assertEquals("New Customer", job.getCustomerName());
        assertEquals(1L, job.getTechnicianId());
    }

    @Test
    void rejectsABookingAtAnIdenticalStartTimeAsAnExistingJob() {
        LocalDateTime start = LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0);
        LocalDateTime end = start.plusHours(1);
        // Technician 1 already has a seeded job starting at 09:00 (see MockDataStore.seed()).

        assertThrows(IllegalStateException.class, () -> service.bookJob(1L, "Conflicting Customer", start, end));
    }

    @Test
    void rejectsABookingForTheExactSameInterval() {
        LocalDateTime start = LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0);

        assertThrows(IllegalStateException.class,
                () -> service.bookJob(1L, "Identical Interval Customer", start, start.plusHours(2)));
    }

    @Test
    void rejectsABookingWithADifferentStartTimeThatOverlapsAnExistingJob() {
        LocalDateTime start = LocalDateTime.now().withHour(10).withMinute(0).withSecond(0).withNano(0);
        LocalDateTime end = start.plusHours(2);
        // Technician 1 has a seeded 09:00-11:00 job.

        IllegalStateException exception = assertThrows(
                IllegalStateException.class,
                () -> service.bookJob(1L, "Overlapping Customer", start, end));

        assertTrue(exception.getMessage().contains("overlapping"));
    }

    @Test
    void rejectsABookingContainedWithinAnExistingJob() {
        LocalDateTime start = LocalDateTime.now().withHour(9).withMinute(30).withSecond(0).withNano(0);

        assertThrows(IllegalStateException.class,
                () -> service.bookJob(1L, "Contained Customer", start, start.plusMinutes(30)));
    }

    @Test
    void rejectsABookingThatContainsAnExistingJob() {
        LocalDateTime start = LocalDateTime.now().withHour(8).withMinute(0).withSecond(0).withNano(0);

        assertThrows(IllegalStateException.class,
                () -> service.bookJob(1L, "Enclosing Customer", start, start.plusHours(4)));
    }

    @Test
    void rejectsBookingsWithLessThan45MinutesAfterAnExistingJob() {
        LocalDateTime endOfExisting = LocalDateTime.now().withHour(11).withMinute(0).withSecond(0).withNano(0);
        for (LocalDateTime start : List.of(endOfExisting, endOfExisting.plusMinutes(45).minusSeconds(1))) {
            IllegalStateException exception = assertThrows(IllegalStateException.class,
                    () -> service.bookJob(1L, "Insufficient Travel Customer", start, start.plusHours(1)));
            assertTrue(exception.getMessage().contains("45 minutes"));
        }
    }

    @Test
    void rejectsBookingsWithLessThan45MinutesBeforeAnExistingJob() {
        LocalDateTime startOfExisting = LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0);
        for (LocalDateTime end : List.of(startOfExisting, startOfExisting.minusMinutes(45).plusSeconds(1))) {
            IllegalStateException exception = assertThrows(IllegalStateException.class,
                    () -> service.bookJob(1L, "Insufficient Travel Customer", end.minusHours(1), end));
            assertTrue(exception.getMessage().contains("45 minutes"));
        }
    }

    @Test
    void acceptsBookingsExactly45MinutesBeforeAndAfterAnExistingJob() {
        LocalDateTime startOfExisting = LocalDateTime.now().withHour(9).withMinute(0).withSecond(0).withNano(0);
        LocalDateTime previousEnd = startOfExisting.minusMinutes(45);
        LocalDateTime nextStart = startOfExisting.plusHours(2).plusMinutes(45);

        Job previous = service.bookJob(1L, "Previous Customer", previousEnd.minusHours(1), previousEnd);
        Job next = service.bookJob(1L, "Next Customer", nextStart, nextStart.plusHours(1));

        assertEquals(previousEnd, previous.getEndTime());
        assertEquals(nextStart, next.getStartTime());
    }

    @Test
    void acceptsADistantBookingEndingAtMaximumDateTime() {
        Job job = service.bookJob(1L, "Distant Customer", LocalDateTime.MAX.minusHours(1), LocalDateTime.MAX);

        assertEquals(LocalDateTime.MAX, job.getEndTime());
    }

    @Test
    void allowsTheSameTimeWindowForADifferentTechnician() {
        LocalDateTime start = LocalDateTime.now().withHour(10).withMinute(0).withSecond(0).withNano(0);

        Job job = service.bookJob(3L, "Different Technician Customer", start, start.plusHours(1));

        assertEquals(3L, job.getTechnicianId());
    }

    @Test
    void dispatchAvailabilityUsesBookingBoundariesAndExcludesOnlyTheTargetJob() {
        LocalDateTime start = LocalDateTime.now().plusDays(1).withHour(14).withMinute(0).withSecond(0).withNano(0);
        LocalDateTime end = start.plusHours(1);
        dataStore.save(new Job(20L, 1L, "Target", start, end, JobStatus.SCHEDULED));
        dataStore.save(new Job(21L, 1L, "Before too close", start.minusHours(1),
                start.minusMinutes(44), JobStatus.SCHEDULED));
        dataStore.save(new Job(22L, 1L, "Before boundary", start.minusHours(2),
                start.minusMinutes(45), JobStatus.SCHEDULED));
        dataStore.save(new Job(23L, 1L, "After too close", end.plusMinutes(44),
                end.plusHours(1), JobStatus.COMPLETED));
        dataStore.save(new Job(24L, 1L, "After boundary", end.plusMinutes(45),
                end.plusHours(2), JobStatus.SCHEDULED));
        dataStore.save(new Job(25L, 1L, "Overlap", start.plusMinutes(30),
                end.plusMinutes(30), JobStatus.SCHEDULED));
        dataStore.save(new Job(26L, 2L, "Other technician", start,
                end, JobStatus.SCHEDULED));

        assertEquals(List.of(21L, 23L, 25L),
                service.getDispatchAvailability(20L, 1L).conflictingJobIds());
        assertEquals(List.of(26L), service.getDispatchAvailability(20L, 2L).conflictingJobIds());
        assertEquals(8, dataStore.getJobsForTechnician(1L).size());
    }

    @Test
    void dispatchAvailabilityRejectsUnknownAndUnscheduledJobs() {
        assertThrows(java.util.NoSuchElementException.class, () -> service.getDispatchAvailability(999L, 1L));
        assertThrows(java.util.NoSuchElementException.class, () -> service.getDispatchAvailability(1L, 999L));
        dataStore.getAllJobs().get(0).setStatus(JobStatus.CANCELLED);
        assertThrows(IllegalStateException.class, () -> service.getDispatchAvailability(1L, 1L));
    }

    @Test
    void rejectsAnEndTimeThatIsNotAfterTheStartTime() {
        LocalDateTime start = LocalDateTime.now().withHour(16).withMinute(0).withSecond(0).withNano(0);

        assertThrows(IllegalArgumentException.class,
                () -> service.bookJob(1L, "Invalid Customer", start, start));
        assertThrows(IllegalArgumentException.class,
                () -> service.bookJob(1L, "Invalid Customer", start, start.minusMinutes(1)));
        assertThrows(IllegalArgumentException.class,
                () -> service.bookJob(1L, "Invalid Customer", null, start));
        assertThrows(IllegalArgumentException.class,
                () -> service.bookJob(1L, "Invalid Customer", start, null));
    }

    @Test
    void concurrentOverlappingBookingsAllowOnlyOneToBeSaved() throws Exception {
        int requestCount = 8;
        LocalDateTime start = LocalDateTime.now().plusDays(1).withHour(8).withMinute(0).withSecond(0).withNano(0);
        CountDownLatch ready = new CountDownLatch(requestCount);
        CountDownLatch startTogether = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(requestCount);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < requestCount; i++) {
                final int requestNumber = i;
                results.add(executor.submit(() -> {
                    ready.countDown();
                    if (!startTogether.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Timed out waiting to start concurrent bookings");
                    }
                    try {
                        service.bookJob(1L, "Concurrent Customer " + requestNumber, start, start.plusHours(1));
                        return true;
                    } catch (IllegalStateException conflict) {
                        return false;
                    }
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS), "Concurrent booking tasks did not become ready");
            startTogether.countDown();

            long successfulBookings = 0;
            for (Future<Boolean> result : results) {
                if (result.get(5, TimeUnit.SECONDS)) {
                    successfulBookings++;
                }
            }

            assertEquals(1, successfulBookings);
            assertEquals(1, dataStore.getJobsForTechnician(1L).stream()
                    .filter(job -> job.getStartTime().equals(start))
                    .count());
        } finally {
            startTogether.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void concurrentBookingsWithinTravelBufferAllowOnlyOneToBeSaved() throws Exception {
        LocalDateTime start = LocalDateTime.now().plusDays(1).withHour(8).withMinute(0).withSecond(0).withNano(0);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch startTogether = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        List<Future<Boolean>> results = new ArrayList<>();

        try {
            for (int i = 0; i < 2; i++) {
                LocalDateTime jobStart = start.plusMinutes(i * 75L);
                results.add(executor.submit(() -> {
                    ready.countDown();
                    if (!startTogether.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Timed out waiting to start concurrent bookings");
                    }
                    try {
                        service.bookJob(1L, "Concurrent Customer", jobStart, jobStart.plusHours(1));
                        return true;
                    } catch (IllegalStateException conflict) {
                        return false;
                    }
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS), "Concurrent booking tasks did not become ready");
            startTogether.countDown();
            int successfulBookings = 0;
            for (Future<Boolean> result : results) {
                if (result.get(5, TimeUnit.SECONDS)) {
                    successfulBookings++;
                }
            }
            assertEquals(1, successfulBookings);
            assertEquals(1, dataStore.getJobsForTechnician(1L).stream()
                    .filter(job -> job.getStartTime().equals(start) || job.getStartTime().equals(start.plusMinutes(75)))
                    .count());
        } finally {
            startTogether.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void throwsForAnUnknownTechnician() {
        LocalDateTime start = LocalDateTime.now().plusDays(1);
        LocalDateTime end = start.plusHours(1);

        assertThrows(IllegalArgumentException.class, () -> service.bookJob(999L, "Nobody", start, end));
    }
}
