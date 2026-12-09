# Ticketmaster Test Suite

A comprehensive, production-quality testing system for the Ticketmaster venue management application.

## Test Coverage

### Business Logic Tests
- User registration and authentication
- Duplicate email/username rejection
- Venue creation with validation
- Role upgrade on first venue
- Protected route access
- Session management

### Security Tests
- User isolation (users cannot access other users' data)
- Unauthorized access prevention
- Invalid/expired token rejection
- SQL injection protection
- Cross-user access control

### Concurrency Tests
- Concurrent venue creation with duplicate names
- Concurrent duplicate email registration
- Concurrent view requests
- Concurrent venue updates
- Concurrent login attempts

### Database Integrity Tests
- Transaction rollback on validation errors
- Foreign key constraints
- Unique constraints
- Session invalidation
- Transaction atomicity
- Data consistency after updates

### Performance Tests
- Baseline performance measurement
- Normal load (20 concurrent users)
- Heavy load (50 concurrent users)
- Stress test (100 concurrent users)
- Latency percentiles (P50, P90, P95, P99)
- Throughput measurements

### Known Coverage Gaps
- WebSocket notifications (`/ws/notifications`) are not covered — they require a running Redis pub/sub and a WS client
- Seat booking / seat replacement flows are exercised only indirectly via the booking endpoints
- Cancelled-slot reactivation and stale-lock recovery (added 2026-12-09) are not covered by automated tests

## Requirements

- Python 3.8+
- httpx (async HTTP client)
- Running Ticketmaster server on http://127.0.0.1:8000

## Installation

The test suite uses the same dependencies as the main project. Ensure you have:

```bash
pip install -r requirements
```

## Running the Tests

### 1. Start the Ticketmaster Server

```bash
uvicorn backend.main.main:app --reload
```

### 2. Run the Test Suite

From the project root directory:

```bash
python tests/run_tests.py
```

### 3. View Results

After execution, two reports will be generated:
- `test_report.json` - Machine-readable JSON report
- `test_report.md` - Human-readable Markdown report

## Test Configuration

Edit `tests/config.py` to customize:

- `base_url` - Target server URL
- `test_timeout` - Maximum test execution time
- `max_concurrent_users` - Maximum concurrent users for load testing
- `cleanup_after_test` - Whether to clean up test data after execution

## Safety Notes

⚠️ **DO NOT run against production**

The test suite:
- Creates test users with generated credentials
- Creates test venues
- Performs load testing
- Attempts security violations

Only run against a development/test environment.

## Test Output

The test suite provides:
- Real-time progress updates
- Pass/fail status for each test
- Detailed error messages
- Performance metrics
- Final assessment (PASSED/FAILED/CRITICAL)

## Architecture

```
tests/
├── __init__.py
├── config.py                    # Test configuration
├── simulated_user.py            # User simulation and factory
├── test_data.py                 # Test data generation
├── authentication.py            # Auth management
├── business_logic_tests.py     # Business rule testing
├── security_tests.py            # Security and authorization
├── concurrency_tests.py         # Race condition testing
├── database_integrity.py       # Database constraint testing
├── performance_tests.py         # Load and performance testing
├── reporter.py                  # Report generation
└── run_tests.py                # Main test runner
```

## Understanding the Results

### Status Codes
- **PASSED** - All tests passed, system is production-ready
- **FAILED** - Some tests failed, fix before production
- **CRITICAL** - Security failures detected, must fix immediately

### Key Metrics
- **Pass Rate** - Percentage of tests that passed
- **Avg Latency** - Average response time in milliseconds
- **Throughput** - Requests per second
- **Error Rate** - Percentage of failed requests

## Troubleshooting

### Server Not Running
```
❌ Server health check failed
```
**Solution**: Start the server with `uvicorn backend.main.main:app --reload`

### Connection Refused
```
Error connecting to server
```
**Solution**: Verify the server is running on the correct port (8000)

### Authentication Failures
```
Authentication verification failed
```
**Solution**: Check that SECRET_KEY is set in .env file

## Extending the Tests

To add new tests:

1. Add test methods to the appropriate test class (e.g., `BusinessLogicTest`)
2. Use the record_result method to log results
3. Follow the pattern: setup → action → verify → record
4. Add the test to the run_all_tests method

Example:
```python
async def test_my_new_feature(self) -> Tuple[bool, str]:
    user = UserFactory.create_user("test_new_1")
    await self.auth_manager.register_user(user)
    
    # Your test logic here
    
    await user.close()
    
    if success:
        self.record_result("My New Feature", True, "Details")
        return True, "Details"
    else:
        self.record_result("My New Feature", False, "Details")
        return False, "Details"
```

## Performance Profiles

The test suite supports multiple load profiles:

- **Baseline**: 1 user, 50 iterations
- **Normal Load**: 20 concurrent users
- **Heavy Load**: 50 concurrent users
- **Stress Test**: 100 concurrent users

Adjust these in `tests/config.py` based on your environment.
