# Prevent part over-reservation

For each part, available stock is on-hand quantity minus the total of its active reservations. The system must never accept reservations that make the active reserved total exceed on-hand stock.

The availability check and reservation write must happen as one atomic, protected operation. Every concurrent reservation for the same inventory must use that operation or an equivalent concurrency-control mechanism. A stock preview or earlier availability check is not sufficient; the reservation operation must check current availability before it writes.

If a request cannot be accepted under the feature's stock policy, it must not change inventory or reservation state.

Tests must exercise concurrent requests competing for the final available units and assert that total accepted reservations never exceed on-hand stock. Also verify that a rejected no-stock request leaves state unchanged.
