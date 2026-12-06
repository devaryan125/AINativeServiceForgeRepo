# No overlapping technician bookings

When booking a job for a technician, reject it if its time interval overlaps any existing job
for that same technician. Treat job intervals as half-open (`[start, end)`): they overlap exactly
when `existing.start < requested.end` and `requested.start < existing.end`. Touching job
intervals do not overlap, but are rejected by the separate travel-buffer check below.

Require at least 45 minutes between consecutive jobs for the same technician, regardless of
whether the requested job is before or after an existing job. A gap of exactly 45 minutes is allowed.

Reject missing or non-positive time ranges as bad input. Ensure the overlap check and save are
atomic, including the travel-buffer check, so simultaneous requests cannot violate either rule.

Return the repository's standard conflict response for rejected bookings. Cover nested and partial
overlaps, travel-buffer boundaries before and after a job, invalid time ranges, concurrent
conflicting requests, and the HTTP conflict/bad-request responses in tests.
