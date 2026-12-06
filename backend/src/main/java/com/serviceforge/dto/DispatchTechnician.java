package com.serviceforge.dto;

import java.util.List;

public record DispatchTechnician(Long id, String name, List<String> skills) {
}
