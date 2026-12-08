package com.serviceforge.service;

/** Explicit signal that the reservation critic cannot evaluate a proposal. */
public class CriticUnavailableException extends RuntimeException {
    public CriticUnavailableException() {
        super("Reservation critic unavailable");
    }

    public CriticUnavailableException(Throwable cause) {
        super("Reservation critic unavailable", cause);
    }
}
