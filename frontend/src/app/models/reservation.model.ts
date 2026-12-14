export interface StockSummary {
  partId: number;
  onHand: number;
  reserved: number;
  available: number;
  lastUpdated?: string;
}

export interface ReservationRequest {
  partId: number;
  jobId: number;
  quantity: number;
}

export interface ReservationResponse {
  partId: number;
  jobId: number;
  requestedQuantity: number;
  reservedQuantity: number;
  unfilledQuantity: number;
  outcome: 'RESERVED' | 'PARTIALLY_RESERVED';
}
