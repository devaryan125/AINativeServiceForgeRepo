package com.serviceforge.service;

import com.serviceforge.model.JobStatus;

import java.util.List;

/** Evaluates structured snapshots only; request notes never reach the critic. */
public interface ReservationCritic {
    record Item(Long partId, int quantity, int onHand, int reserved) {}
    record Proposal(JobStatus jobStatus, List<Item> items) {
        public Proposal {
            items = List.copyOf(items);
        }
    }

    /** Return false to reject, or throw CriticUnavailableException when evaluation is unavailable. */
    boolean approve(Proposal proposal);
}
