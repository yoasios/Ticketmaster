# Booking Scheduling and Availability System

## Problem Solved

The previous implementation had a critical flaw:
- Setting venue status to "booked" permanently blocked ALL future bookings
- This violated the 6-day gap rule which allows bookings 6+ days apart
- Required a background scanner to reset status, which is unreliable

## New Solution: Hybrid Redis + Database Approach

### Two-Layer Protection

#### Layer 1: Redis (Real-time Availability)
- **Purpose**: Prevent overlapping bookings during active rental period
- **Mechanism**: 
  - When booking is created: `cache.set_venue_booked(venue_id, duration_hours)`
  - Redis key automatically expires after the rental duration
  - No background process needed - Redis handles expiry automatically
  - Key format: `venue:{venue_id}:booked`
  - TTL = duration_hours × 3600 seconds

- **Check before booking**: `cache.is_venue_booked(venue_id)`
  - Returns true if venue is currently in active rental period
  - Returns false if rental period ended (key expired) or no active booking

- **Cancellation**: `cache.clear_venue_booking(venue_id)`
  - Immediately clears the Redis key
  - Makes venue available for rebooking right away

#### Layer 2: Database (6-Day Gap Rule)
- **Purpose**: Ensure booking dates are at least 6 days apart
- **Mechanism**:
  - Query all confirmed bookings for the venue
  - Calculate date gap between new booking and existing bookings
  - Reject if gap < 6 days
  - This persists across server restarts

### How It Works Together

#### Scenario 1: Booking During Active Rental
```
User A books Venue X for 2 hours on 2026-11-29
→ Redis key set: venue:X:booked (TTL = 2 hours)
→ Database record created

User B tries to book Venue X on 2026-11-29 (same day)
→ Redis check: is_venue_booked(X) = true
→ Rejected: "Venue is currently booked and unavailable"
```

#### Scenario 2: Booking After Rental Expiry
```
User A booked Venue X for 2 hours on 2026-11-29
→ Redis key expires after 2 hours
→ Database record still exists (for history)

User B tries to book Venue X on 2026-11-29 (3 hours later)
→ Redis check: is_venue_booked(X) = false (key expired)
→ Database check: No confirmed bookings within 6 days
→ Allowed: Booking succeeds
```

#### Scenario 3: Booking 6+ Days Apart
```
User A booked Venue X on 2026-11-29
→ Redis key expired after duration
→ Database record exists

User B tries to book Venue X on 2026-12-05 (6 days later)
→ Redis check: is_venue_booked(X) = false
→ Database check: Date gap = 6 days ✓
→ Allowed: Booking succeeds
```

#### Scenario 4: Booking < 6 Days Apart
```
User A booked Venue X on 2026-11-29
→ Database record exists

User B tries to book Venue X on 2026-12-03 (4 days later)
→ Redis check: is_venue_booked(X) = false (expired)
→ Database check: Date gap = 4 days ✗
→ Rejected: "New booking must be at least 6 days away"
```

#### Scenario 5: Cancellation
```
User A booked Venue X for 24 hours
→ Redis key set with 24-hour TTL

User A cancels booking
→ Redis key immediately cleared
→ Venue becomes available for rebooking
→ No need to wait for TTL expiry
```

## Benefits

### ✅ No Background Process Needed
- Redis handles TTL expiry automatically
- No scanner required to check and reset venue status
- Works even if server is offline

### ✅ Real-time Availability
- Redis provides O(1) availability check
- No database query needed for current status
- Instant response to users

### ✅ Graceful Degradation
- If Redis is down, system falls back to database-only mode
- 6-day gap rule still enforced via database
- Bookings still work, just without real-time overlap protection

### ✅ Queue Support
- Multiple users can queue for the same venue
- They just need to wait for current rental to expire
- Or wait 6 days from last booking date
- No manual queue management needed

### ✅ Atomic Operations
- Booking creation is atomic (database transaction)
- Redis expiry is automatic (built-in feature)
- Cancellation clears both database and Redis state

## Database Schema Changes

### Venues Table
- **No changes needed** - venue.status is no longer used for availability
- Status can remain "active" for all bookable venues
- Redis handles real-time availability

### Bookings Table
- **Unique constraint added**: `(venue_id, user_id, date)`
- Prevents duplicate bookings at database level
- Works even if frontend validation is bypassed

## API Changes

### POST /book_venue
```python
# New check before booking
if cache.is_venue_booked(venue_id):
    raise HTTPException(409, "Venue is currently booked")

# Existing 6-day gap check still applies
# Database constraint still prevents duplicates

# After successful booking
cache.set_venue_booked(venue_id, duration_hours)
```

### PUT /cancel_booking/{booking_id}
```python
# No longer updates venue.status in database
# Instead clears Redis booking status
cache.clear_venue_booking(venue_id)
```

## Testing Recommendations

1. **Test Redis expiry**:
   - Book venue for 1 hour
   - Wait 1 hour
   - Try to book again - should succeed

2. **Test cancellation**:
   - Book venue for 24 hours
   - Cancel immediately
   - Try to book again - should succeed immediately

3. **Test 6-day gap**:
   - Book venue on day 0
   - Try to book on day 3 - should fail
   - Try to book on day 6 - should succeed

4. **Test Redis failure**:
   - Stop Redis server
   - Book venue - should still work (database-only mode)
   - 6-day gap rule still enforced

5. **Test concurrent bookings**:
   - Multiple users try to book same venue simultaneously
   - Only one should succeed (atomicity + Redis check)

## Updates Since Initial Implementation (2026-12-09)

### Cancelled slots are reactivatable
- `book_venue` reactivates a cancelled `book_venue` row in place (same `book_id`) when the same user rebooks the same venue/date — the `UNIQUE(venue_id, user_id, date)` constraint previously made cancelled slots permanently unbookable (409).
- `book_seat` and `replace_seat` do the same for `seat_bookings` rows (`UNIQUE(book_id, seat_number, seat_section)`), preserving `participant_id`.

### Event cancellation cascades to seats
- `cancel_booking` now sets all `booked` `seat_bookings` rows for the event to `cancelled` (previously they stayed `booked` forever) and releases their Redis locks.

### Stale-lock self-healing
- Redis lock values now store `user_id:unix_timestamp`; `unlock_seat` verifies ownership via the prefix.
- `is_seat_lock_stale()` (>120s) lets `book_seat`/`replace_seat` force-clear orphaned locks and retry once when the DB shows the seat free.
- `book_venue` clears an orphaned venue lock (zero confirmed bookings) and retries once.

### Enum key bug fixed
- `seat_section` is a SQLAlchemy enum; f-string keys produced `SeatSection.MIDDLE` instead of `middle`, so `cancel_seat_booking`/`replace_seat` never actually unlocked seats in Redis. All key builders now normalize via `.value` — this was the root cause of "cancelled seats still show busy".

### Real-time notifications
- All booking mutations emit WebSocket notifications via Redis pub/sub (`notify:user:{id}`) — see README "WebSocket Endpoints".

## Migration Notes

- Database recreation required for unique constraint
- Redis must be running for full protection
- Old bookings in database will work fine
- No data migration needed
