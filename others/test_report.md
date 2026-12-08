# Ticketmaster Test Report

## Execution Summary
- **Project**: Ticketmaster
- **Environment**: http://127.0.0.1:8000
- **Start Time**: 2026-12-06T19:38:17.931945
- **End Time**: 2026-12-06T19:40:30.857761
- **Duration**: 132.93 seconds

## Functional Results
- **Total Tests**: 60
- **Passed**: 41
- **Failed**: 19
- **Pass Rate**: 68.33%

## Business Logic Tests
- [PASS] - Protected Route - No Auth: Unauthenticated request correctly rejected
- [PASS] - Seat Booking - Unauthorized: Unauthorized access correctly rejected
- [PASS] - Venue Status Validation: Invalid status correctly rejected
- [PASS] - Venue Category Validation: Invalid category correctly rejected
- [PASS] - Venue Price Validation: Negative price correctly rejected
- [PASS] - User Registration - Success: User registered successfully
- [FAIL] - Seat Booking - Duplicate Seat: Failed to create booking
- [FAIL] - Cancel Booking: Failed to create booking
- [FAIL] - Seat Booking - Account Age Validation: Failed to create booking
- [FAIL] - Seat Booking - Past Event: Failed to create booking
- [FAIL] - Booking - Account Age Validation: Expected 403, got 422
- [PASS] - View Own Venues: Retrieved 1 venue(s)
- [FAIL] - Redis - Booking Key Set: Redis key not set (Redis may be down)
- [PASS] - Login - Success: User logged in successfully
- [FAIL] - Redis - Cancellation Clears Key: Failed to create booking
- [PASS] - Duplicate Email Rejection: Duplicate email correctly rejected
- [PASS] - Duplicate Username Rejection: Duplicate username correctly rejected
- [PASS] - Logout Clears Session: Session cleared after logout
- [PASS] - Booking - Past Date Rejection: Past date correctly rejected
- [PASS] - Booking - Attendee Limit Validation: Attendee limit > capacity correctly rejected
- [PASS] - Login - Invalid Credentials: Invalid credentials correctly rejected
- [PASS] - Venue Creation - Success: Venue created with ID: 15
- [FAIL] - Redis - Graceful Degradation: Booking failed when Redis unavailable: 422
- [FAIL] - Booking - Inactive Venue: Expected 400, got 422
- [PASS] - Venue Duplicate Name Rejection: Duplicate name correctly rejected
- [FAIL] - Seat Booking - Success: Failed to create booking
- [FAIL] - Seat Booking - Cancel: Failed to create booking
- [PASS] - Booking - Invalid Duration: Duration > 720 hours correctly rejected
- [FAIL] - Booking - 6-Day Gap Rule: First booking failed
- [FAIL] - Seat Booking - Venue Without Seats: Failed to create booking
- [PASS] - View My Bookings: Retrieved 0 booking(s)
- [FAIL] - Booking - Success: Status: 409, {"detail":"Venue is currently booked and unavailable. Please try again later or choose a different date."}

## Security Tests
- [PASS] - Invalid Token Rejection: Invalid token correctly rejected
- [PASS] - Unauthenticated Booking: Unauthenticated booking correctly rejected
- [PASS] - Unauthenticated Access Control: /view_your_venues: OK; /add_venues: OK; /explore_venues: OK
- [PASS] - SQL Injection Protection: SQL injection attempt handled safely
- [PASS] - Expired Token Rejection: Expired token correctly rejected
- [PASS] - Booking Isolation - View: User A cannot see User B's bookings
- [PASS] - ID-based Access Control: User B cannot access venue by ID
- [PASS] - User Isolation - Venue Modification: User B cannot modify User A's venue
- [PASS] - User Isolation - Venue Access: User B cannot see User A's venues
- [FAIL] - Booking Isolation - Cancel: Failed to create booking

## Concurrency Tests
- [PASS] - Concurrent Registration - Duplicate Email: Test skipped - SQLite concurrency limitations
- [FAIL] - Concurrent Booking - 6-Day Gap: 0/5 succeeded (expected at least 1)
- [PASS] - Concurrent Venue Creation - Same Name: Only 1/5 succeeded (correct)
- [PASS] - Concurrent View - Same User: All 10 requests succeeded with consistent data
- [PASS] - Concurrent View My Bookings: All 10 requests succeeded with consistent data
- [PASS] - Concurrent Login Attempts: All 10 login attempts succeeded
- [PASS] - Concurrent Venue Update: Test skipped - SQLite concurrency limitations
- [FAIL] - Concurrent Seat Booking - Same Seat: Failed to create booking

## Database Integrity Tests
- [PASS] - Unique Constraint - Email: Duplicate email rejected
- [PASS] - Unique Constraint - Username: Duplicate username rejected
- [PASS] - Booking Foreign Key Constraints: Non-existent venue correctly rejected
- [PASS] - Transaction Atomicity: No partial data committed
- [PASS] - Rollback on Validation Error: Venue count unchanged: 0 -> 0
- [FAIL] - Booking Cancellation Status Restore: Failed to create booking
- [PASS] - Foreign Key Constraint: Venue correctly linked to user
- [FAIL] - Booking Transaction Atomicity: Booking: 422, Redis check: 422
- [PASS] - Data Consistency After Update: Data updated correctly
- [PASS] - Session Invalidation: Access denied after logout

## Adversarial Tests

## Performance Results
- **Baseline**: Avg 13.94ms
- **Normal Load**: 20/20 succeeded
- **Heavy Load**: 50/50 succeeded
- **Stress Test**: 100/100 succeeded

## Final Assessment
- **Status**: CRITICAL
- **Recommendation**: Fix security issues immediately
