package com.serviceforge.dto;

import java.util.List;

public record DispatchAvailability(Long jobId, Long technicianId, List<Long> conflictingJobIds) {
}
