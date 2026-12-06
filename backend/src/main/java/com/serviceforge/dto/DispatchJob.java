package com.serviceforge.dto;

import com.serviceforge.model.JobStatus;
import java.time.LocalDateTime;
import java.util.List;

public record DispatchJob(Long id, Long assignedTechnicianId, String customerName, String requiredSkill,
                          LocalDateTime startTime, LocalDateTime endTime, JobStatus status,
                          List<ReservedPart> reservations) {
    public record ReservedPart(Long partId, String sku, int quantity) {
    }
}
