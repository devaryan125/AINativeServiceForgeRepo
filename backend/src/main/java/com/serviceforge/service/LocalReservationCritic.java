package com.serviceforge.service;

import com.serviceforge.model.JobStatus;
import org.springframework.stereotype.Component;

import java.util.HashSet;

@Component
public class LocalReservationCritic implements ReservationCritic {
    @Override
    public boolean approve(Proposal proposal) {
        if (proposal == null || proposal.jobStatus() != JobStatus.SCHEDULED || proposal.items().isEmpty()) {
            return false;
        }
        var parts = new HashSet<Long>();
        for (Item item : proposal.items()) {
            if (item == null || item.partId() == null || !parts.add(item.partId())
                    || item.quantity() <= 0 || item.onHand() < 0 || item.reserved() < 0
                    || (long) item.reserved() + item.quantity() > item.onHand()) {
                return false;
            }
        }
        return true;
    }
}
