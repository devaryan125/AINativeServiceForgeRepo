package com.serviceforge.service;

import com.serviceforge.data.MockDataStore;
import com.serviceforge.dto.DispatchJob;
import com.serviceforge.dto.DispatchPart;
import com.serviceforge.dto.DispatchPolicy;
import com.serviceforge.dto.DispatchTechnician;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class DispatchService {
    private final MockDataStore store;

    public DispatchService(MockDataStore store) {
        this.store = store;
    }

    public List<DispatchTechnician> technicians() {
        return store.getDispatchTechnicians();
    }

    public List<DispatchPart> parts() {
        return store.getDispatchParts();
    }

    public List<DispatchJob> jobs() {
        return store.getDispatchJobs();
    }

    public DispatchPolicy policy() {
        return new DispatchPolicy(TechnicianAvailabilityService.TRAVEL_BUFFER_MINUTES);
    }

}
