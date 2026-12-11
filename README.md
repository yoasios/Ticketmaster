# Ticketmaster - Venue & Event Booking System

A comprehensive venue and event booking system with seat-level reservations, built with Python FastAPI backend and vanilla HTML/CSS/JavaScript frontend.

## 🌟 Features

### Core Functionality
- **Venue Management**: Users can add, view, and update their own venues
- **Event Hosting**: Users can book venues to host events with custom pricing
- **Seat Booking**: Visual seat map for venues with 55+ capacity
- **Event Browsing**: Browse events hosted by other users
- **User Authentication**: Registration, login, and session management

### Advanced Features
- **Redis Locking**: Atomic seat locking to prevent double bookings
- **Section Pricing**: Different prices for front, middle, and back seats
- **Seat Replacement**: Replace booked seats with atomic transactions
- **Event Updates**: Update event details (name, description, attendee limit)
- **Concurrency Protection**: Production-level handling of concurrent operations
- **Account Age Validation**: 5-day account age requirement for bookings
- **Input Sanitization**: XSS and SQL injection prevention
- **Rate Limiting**: Redis-based rate limiting on auth endpoints
- **Real-Time Notifications**: WebSocket push notifications backed by Redis pub/sub (works behind load balancers, no sticky sessions)
- **Events Discovery**: Search + filter bar (text, category, location, date, price range) with clickable facet metadata and fully clickable cards
- **Cancelled-Slot Reactivation**: Cancelled bookings/seats can be rebooked — the cancelled row is reactivated instead of violating unique constraints
- **Stale Lock Recovery**: Orphaned Redis locks (from crashes or the pre-fix enum-key bug) are detected and self-healed on booking attempts

## 🛠 Tech Stack

### Backend
- **Python 3.8+**
- **FastAPI** - Modern web framework with automatic OpenAPI documentation
- **SQLAlchemy** - ORM for database operations
- **SQLite** - Database (can be switched to PostgreSQL/MySQL)
- **Redis** - Caching, distributed locking, and pub/sub for notifications
- **WebSockets** (`websockets` package) - Real-time notification delivery
- **Pydantic** - Data validation with automatic type conversion
- **Passlib/Bcrypt** - Password hashing with salt

### Frontend
- **Vanilla HTML5** - Semantic markup
- **CSS3** with CSS variables for theming
- **Vanilla JavaScript (ES6+)** - No frameworks, pure DOM manipulation
- Safe DOM builder function to prevent XSS attacks

## 📦 Installation

### Prerequisites
- Python 3.8 or higher
- Redis server (optional, but recommended for full functionality)
- pip package manager

### Setup Steps

1. **Clone the repository**
```bash
git clone https://github.com/yoasios/Ticketmaster.git
cd Ticketmaster
```

2. **Create virtual environment**
```bash
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r others/requirements
```

> **Note:** The requirements file includes `websockets`, which is required for the `/ws/notifications` endpoint. Without it, uvicorn treats WebSocket upgrades as plain HTTP (404). If you installed dependencies before this feature, run `pip install websockets`.

4. **Install Redis (optional but recommended)**
```bash
# On Windows (using Chocolatey):
choco install redis-64

# On Linux/Mac:
sudo apt-get install redis-server  # Ubuntu/Debian
brew install redis                  # macOS
```

5. **Start Redis server**
```bash
redis-server
```

## 🚀 Running the Application

### Start the Backend Server
```bash
uvicorn backend.main.main:app --host 127.0.0.1 --port 8000 --reload
```

The server will be available at: `http://127.0.0.1:8000`

### Access the Frontend
Open your browser and navigate to: `http://127.0.0.1:8000`

The application will automatically redirect to:
- Login page if not authenticated
- Home page if authenticated

### API Documentation
FastAPI automatically generates interactive API documentation:
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

## 📁 Project Structure

```
Ticketmaster/
├── backend/
│   ├── main/
│   │   └── main.py              # FastAPI application entry point
│   ├── models/                  # SQLAlchemy models
│   │   ├── book_venue.py        # Event/booking model
│   │   ├── participate_in_event.py  # Seat booking model
│   │   ├── user_data.py         # User model
│   │   └── venues_data.py       # Venue model
│   ├── routes/                  # API endpoints (1 route per file)
│   │   ├── add_venues.py
│   │   ├── book_seat.py
│   │   ├── book_venue.py
│   │   ├── cancel_booking.py
│   │   ├── cancel_seat_booking.py
│   │   ├── explore_events.py
│   │   ├── explore_venues.py
│   │   ├── get_event_seats.py
│   │   ├── get_my_seat_bookings.py
│   │   ├── get_venue.py
│   │   ├── health_check.py
│   │   ├── login.py
│   │   ├── logout.py
│   │   ├── my_bookings.py
│   │   ├── protected.py
│   │   ├── refresh_db.py
│   │   ├── replace_seat.py
│   │   ├── search_venues.py
│   │   ├── signin.py
│   │   ├── update_event.py
│   │   ├── update_your_venues.py
│   │   ├── venue_bookings.py
│   │   ├── view_your_venues.py
│   │   └── ws_notifications.py   # WebSocket notification endpoint
│   ├── notifications.py          # Notification manager (Redis pub/sub fan-out)
│   ├── schemas/                 # Pydantic schemas
│   │   ├── bookin_input.py
│   │   ├── seat_booking_input.py
│   │   ├── update_event_input.py
│   │   └── venues_input.py
│   ├── redis/
│   │   └── redis_client.py      # Redis caching and locking
│   ├── security/
│   │   ├── input_sanitizer.py   # Input validation
│   │   └── rate_limiter.py      # Rate limiting
│   ├── auth/
│   │   ├── auth.py              # Authentication logic
│   │   └── hash.py              # Password hashing
│   └── utility/
│       └── database.py          # Database connection
├── frontend/
│   ├── css/
│   │   ├── base.css              # Reset, variables, typography
│   │   ├── components.css        # Cards, buttons, forms, badges
│   │   ├── effects.css           # Animations, transitions, toasts
│   │   ├── style.css             # Layout and page styles
│   │   └── themes.css            # Neon theme definitions
│   ├── js/
│   │   ├── api.js               # API calls
│   │   ├── auth.js              # Authentication
│   │   ├── bookings.js          # Booking logic
│   │   ├── config.js            # Configuration
│   │   ├── event-detail.js      # Event detail page logic
│   │   ├── events.js            # Events page logic (filters, facets)
│   │   ├── main.js              # Page initialization
│   │   ├── notifications.js     # WebSocket client, bell, toasts
│   │   ├── owner.js             # Venue owner page logic
│   │   ├── seats.js             # Seat booking logic
│   │   ├── theme.js             # Theme switching
│   │   ├── utils.js             # Utility functions
│   │   └── venues.js            # Venue logic
│   ├── book-seats.html          # Seat booking page
│   ├── event-detail.html        # Event detail page
│   ├── event-seats.html         # View event seats
│   ├── explore-events.html      # Browse events (search + filters)
│   ├── index.html               # Home page (browse venues)
│   ├── login.html               # Login page
│   ├── my-bookings.html         # User's bookings
│   ├── my-seat-bookings.html    # User's seat bookings
│   ├── my-venues.html           # User's venues
│   ├── register.html            # Registration page
│   ├── update-event.html        # Update event details
│   ├── venue-detail.html        # Venue details page
│   └── venue.html               # Venue booking page
├── tests/                       # Test suite
│   ├── business_logic_tests.py
│   ├── concurrency_tests.py
│   ├── database_integrity.py
│   ├── security_tests.py
│   ├── simulated_user.py
│   └── test_helpers.py
├── others/                      # Utility scripts
│   ├── recreate_database.py     # Recreate database
│   ├── setup_test_user.py       # Create test user
│   ├── simple_com_test.py       # Simple integration test
│   ├── stress_test_seats.py     # Stress test for seat booking
│   └── requirements             # Python dependencies
└── ticketmaster.db              # SQLite database (created on first run)
```

## 📊 Database Schema

### Users (`user` table)
```python
- id (Integer, Primary Key, Auto-increment)
- email (String, Unique, Not Null)
- username (String, Unique, Not Null)
- hash_password (String, Not Null) - Bcrypt hashed with salt
- created_at (DateTime, Not Null) - Account creation timestamp
- account_age_days (Integer, Default: 0) - Calculated age in days
```

**Purpose**: Stores user authentication data. Passwords are hashed using bcrypt with automatic salt generation.

**Indexes**: 
- Primary key on `id`
- Unique index on `email`
- Unique index on `username`

### Venues (`venues` table)
```python
- venue_id (Integer, Primary Key, Auto-increment)
- user_id (Integer, Foreign Key to user.id, Not Null)
- name (String, Not Null)
- description (String, Nullable)
- location (String, Not Null)
- category (String, Not Null)
- price_per_hour (Float, Not Null)
- max_capacity (Integer, Not Null)
- front_seats (Integer, Nullable) - Front section capacity
- middle_seats (Integer, Nullable) - Middle section capacity
- back_seats (Integer, Nullable) - Back section capacity
- status (String, Default: "active") - active, inactive, booked
- created_at (DateTime, Not Null)
```

**Purpose**: Stores venue information. Venues with 55+ capacity must specify seat breakdowns (front, middle, back seats).

**Business Rules**:
- `max_capacity >= 55` requires all three seat sections to be specified
- `max_capacity < 55` must not specify seat sections
- Section counts must sum exactly to `max_capacity`
- Status automatically managed by booking system (booked status set by Redis lock)

**Indexes**:
- Primary key on `venue_id`
- Foreign key on `user_id`
- Index on `status` for efficient filtering

### Bookings (`book_venue` table)
```python
- book_id (Integer, Primary Key, Auto-increment)
- user_id (Integer, Foreign Key to user.id, Not Null)
- venue_id (Integer, Foreign Key to venues.venue_id, Not Null)
- name_event (String, Not Null)
- description (String, Nullable)
- date (DateTime, Not Null) - Event date
- entry_time (DateTime, Not Null) - Event start time
- how_long (Integer, Not Null) - Duration in hours
- how_many_people (Integer, Nullable) - Attendee limit
- total_price (Float, Not Null) - Calculated by backend
- status (String, Default: "confirmed") - confirmed, cancelled, completed
- created_at (DateTime, Not Null)
- front_seat_price (Float, Nullable) - Front section seat price
- middle_seat_price (Float, Nullable) - Middle section seat price
- back_seat_price (Float, Nullable) - Back section seat price
```

**Purpose**: Stores event bookings. Links users to venues for specific dates/times.

**Unique Constraint**: `unique_booking_per_user_venue_date` on (venue_id, user_id, date) - prevents same user from booking same venue on same date. If the existing row is cancelled, `book_venue` reactivates it in place (same `book_id`) so the slot can be rebooked.

**Business Rules**:
- Total price calculated by backend based on venue price per hour × duration
- Section pricing optional, but required for seat booking to work correctly
- Rebooking limit: Same venue cannot be rebooked within 6 days (enforced by Redis)

**Indexes**:
- Primary key on `book_id`
- Foreign key on `user_id` with CASCADE delete
- Foreign key on `venue_id`
- Unique constraint on (venue_id, user_id, date)
- Index on `status` for efficient filtering

### Seat Bookings (`seat_bookings` table)
```python
- participant_id (Integer, Primary Key, Auto-increment)
- book_id (Integer, Foreign Key to book_venue.book_id, CASCADE delete, Not Null)
- user_id (Integer, Foreign Key to user.id, Not Null)
- venue_id (Integer, Foreign Key to venues.venue_id, Not Null)
- seat_number (Integer, Not Null)
- seat_section (Enum: front, middle, back, Not Null)
- seat_price (Float, Nullable) - Derived from booking section pricing
- status (String, Default: "booked") - booked, cancelled
- booked_at (DateTime, Default: UTC now)
- cancelled_at (DateTime, Nullable)
- expires_at (DateTime, Nullable) - Event end time for auto-expiration
```

**Purpose**: Stores individual seat reservations for events.

**Unique Constraint**: `unique_seat_per_booking` on (book_id, seat_number, seat_section) - prevents double booking same seat. Cancelled rows keep their slot, so `book_seat`/`replace_seat` **reactivate** a cancelled row in place (same `participant_id`) instead of inserting — cancelled seats remain rebookable.

**Cascade Delete**: If the booking row itself is deleted, all associated seat bookings are automatically deleted.

**Business Rules**:
- `expires_at` set to event end time (booking.date + booking.how_long)
- Only venues with 55+ capacity can have seat bookings
- Seat number must be within section capacity
- Redis lock prevents concurrent booking of same seat

**Indexes**:
- Primary key on `participant_id`
- Foreign key on `book_id` with CASCADE delete
- Foreign key on `user_id`
- Foreign key on `venue_id`
- Unique constraint on (book_id, seat_number, seat_section)
- Index on `status` for efficient filtering

## 🔌 API Endpoints - Detailed Documentation

### Authentication Endpoints

#### POST `/signin` - Register New User
**File**: `backend/routes/signin.py`

**Function**: `signin(users: UserSignIn, response: Response, db: Session)`

**Purpose**: Register a new user account.

**Input Schema** (`UserSignIn`):
```python
- email (str, required) - User email (must be unique)
- username (str, required) - Username (must be unique)
- hash_password (str, required) - Plain text password
```

**Validation Steps**:
1. Check if email already exists in database → HTTP 400 if duplicate
2. Check if username already exists in database → HTTP 400 if duplicate
3. Hash password using bcrypt with salt
4. Create new User record
5. Set authentication cookie
6. Return success message

**Error Handling**:
- **400 Bad Request**: Email or username already exists
- **500 Internal Server Error**: Database failure or unexpected error

**Response**:
```json
{
  "message": "User registered successfully"
}
```

**Security Features**:
- Email uniqueness check prevents duplicate accounts
- Username uniqueness check prevents duplicate accounts
- Password hashing prevents plaintext storage
- HTTP-only cookie prevents XSS token theft

---

#### POST `/login` - Login User
**File**: `backend/routes/login.py`

**Function**: `login(users: UserLogin, response: Response, db: Session)`

**Purpose**: Authenticate existing user and create session.

**Input Schema** (`UserLogin`):
```python
- email (str, required) - User email
- hash_password (str, required) - Plain text password
```

**Validation Steps**:
1. Query user by email → HTTP 404 if not found
2. Verify password using bcrypt → HTTP 401 if invalid
3. Set authentication cookie with user_id
4. Return success message

**Error Handling**:
- **404 Not Found**: User with email not found
- **401 Unauthorized**: Invalid password
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "message": "Login successful"
}
```

**Security Features**:
- Bcrypt verification prevents timing attacks
- HTTP-only cookie prevents XSS token theft
- No password in response prevents leakage

---

#### POST `/logout` - Logout User
**File**: `backend/routes/logout.py`

**Function**: `logout(response: Response)`

**Purpose**: Destroy user session.

**Validation Steps**:
1. Delete authentication cookie
2. Return success message

**Error Handling**: None (always succeeds)

**Response**:
```json
{
  "message": "Logged out successfully"
}
```

**Security Features**:
- Cookie deletion prevents session hijacking

---

#### GET `/protected` - Check Authentication
**File**: `backend/routes/protected.py`

**Function**: `protected_route(user_id: int = Depends(get_authenticated_user))`

**Purpose**: Verify user is authenticated and return user ID.

**Validation Steps**:
1. Extract user_id from cookie via `get_authenticated_user` dependency
2. Return user_id

**Error Handling**:
- **401 Unauthorized**: No valid session cookie

**Response**:
```json
{
  "user_id": 123,
  "message": "Access granted"
}
```

**Security Features**:
- Used by frontend to check auth status without exposing sensitive data

---

### Venue Endpoints

#### GET `/explore_venues` - Browse All Venues
**File**: `backend/routes/explore_venues.py`

**Function**: `explore_venues(category: str = None, skip: int = 0, limit: int = 12, db: Session, user_id: int)`

**Purpose**: Retrieve paginated list of active venues with optional category filter.

**Query Parameters**:
- `category` (str, optional) - Filter by venue category
- `skip` (int, default: 0) - Number of venues to skip (pagination)
- `limit` (int, default: 12, max: 100) - Number of venues to return

**Validation Steps**:
1. Check Redis cache for cached results (2 min TTL)
2. If cache miss, query database for active venues
3. Apply category filter if provided
4. Apply pagination (skip/limit)
5. Store results in Redis cache
6. Return venues with total count

**Error Handling**:
- **500 Internal Server Error**: Database failure or Redis failure (graceful degradation)

**Response**:
```json
{
  "venues": [
    {
      "venue_id": 1,
      "name": "Grand Hall",
      "location": "New York",
      "category": "Concert Hall",
      "price_per_hour": 500.0,
      "max_capacity": 200,
      "front_seats": 50,
      "middle_seats": 75,
      "back_seats": 75,
      "status": "active"
    }
  ],
  "total": 150,
  "skip": 0,
  "limit": 12,
  "has_more": true
}
```

**Advanced Features**:
- Redis caching reduces database load
- Pagination prevents large result sets
- Category filtering enables targeted browsing

---

#### GET `/search_venues` - Search Venues
**File**: `backend/routes/search_venues.py`

**Function**: `search_venues(q: str, category: str = None, min_price: int = None, max_price: int = None, skip: int = 0, limit: int = 20, db: Session, user_id: int)`

**Purpose**: Search venues by name, location, or description with optional filters.

**Query Parameters**:
- `q` (str, required, min_length: 1) - Search query
- `category` (str, optional) - Filter by category
- `min_price` (int, optional, ge: 0) - Minimum price per hour
- `max_price` (int, optional, ge: 0) - Maximum price per hour
- `skip` (int, default: 0) - Pagination offset
- `limit` (int, default: 20, max: 100) - Results per page

**Validation Steps**:
1. Check Redis cache for cached search results (2 min TTL)
2. If cache miss, build database query with filters
3. Search in: name, location, description (case-insensitive OR)
4. Apply category filter if provided
5. Apply price range filter if provided
6. Apply pagination
7. Store results in Redis cache
8. Return venues with total count

**Error Handling**:
- **500 Internal Server Error**: Database failure or Redis failure (graceful degradation)

**Response**:
```json
{
  "venues": [...],
  "total": 25,
  "skip": 0,
  "limit": 20,
  "has_more": false
}
```

**Advanced Features**:
- Full-text search across multiple fields
- Redis caching prevents repeated expensive queries
- Price range filtering enables budget-based searches

---

#### GET `/venue/{venue_id}` - Get Venue Details
**File**: `backend/routes/get_venue.py`

**Function**: `get_venue(venue_id: int, db: Session, user_id: int)`

**Purpose**: Retrieve detailed information about a specific venue.

**Path Parameters**:
- `venue_id` (int, required) - Venue ID

**Validation Steps**:
1. Query venue by ID
2. HTTP 404 if not found
3. Return venue details with seat breakdown

**Error Handling**:
- **404 Not Found**: Venue with ID not found
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "venue_id": 1,
  "name": "Grand Hall",
  "description": "A beautiful concert hall",
  "location": "New York",
  "price_per_hour": 500.0,
  "category": "Concert Hall",
  "status": "active",
  "user_id": 5,
  "created_at": "2024-01-01T00:00:00",
  "max_capacity": 200,
  "front_seats": 50,
  "middle_seats": 75,
  "back_seats": 75
}
```

---

#### POST `/add_venues` - Add New Venue
**File**: `backend/routes/add_venues.py`

**Function**: `add_venues(event_data: VenuesSchema, request: Request, response: Response, db: Session, user_id: int)`

**Purpose**: Create a new venue owned by the authenticated user.

**Input Schema** (`VenuesSchema`):
```python
- name (str, required) - Venue name
- description (str, optional) - Venue description
- location (str, required) - Venue location
- category (str, required) - Venue category
- price_per_hour (float, required, gt: 0) - Hourly rate
- max_capacity (int, required, gt: 0) - Maximum capacity
- front_seats (int, required for 55+ capacity) - Front section capacity
- middle_seats (int, required for 55+ capacity) - Middle section capacity
- back_seats (int, required for 55+ capacity) - Back section capacity
- status (str, default: "active") - active or inactive
```

**Validation Steps**:
1. Validate status is "active" or "inactive" → HTTP 400 if invalid
2. Validate price_per_hour > 0 → HTTP 400 if invalid
3. Validate max_capacity > 0 → HTTP 400 if invalid
4. Validate seat breakdown:
   - If max_capacity >= 55, all three sections must be specified and sum to max_capacity
   - If max_capacity < 55, seat sections must be omitted
   → HTTP 422/400 if invalid
5. Sanitize inputs using input sanitizer
6. Create venue record with user_id
7. Clear venue-related Redis cache
8. Return success with venue_id

**Error Handling**:
- **400 Bad Request**: Invalid status, price, capacity, or seat breakdown
- **500 Internal Server Error**: Database failure or sanitization error

**Response**:
```json
{
  "message": "Venue added successfully",
  "venue_id": 123
}
```

**Advanced Features**:
- Input sanitization prevents XSS attacks
- Seat breakdown validation ensures data integrity
- Redis cache invalidation ensures fresh data

---

#### GET `/view_your_venues` - Get User's Venues
**File**: `backend/routes/view_your_venues.py`

**Function**: `view_your_venues(db: Session, user_id: int)`

**Purpose**: Retrieve all venues owned by the authenticated user.

**Validation Steps**:
1. Query venues where user_id matches authenticated user
2. Return clean venue data without SQLAlchemy internals

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**:
```json
[
  {
    "venue_id": 1,
    "name": "My Venue",
    "description": "...",
    "location": "...",
    "price_per_hour": 100.0,
    "category": "...",
    "status": "active",
    "created_at": "2024-01-01T00:00:00",
    "max_capacity": 50,
    "front_seats": null,
    "middle_seats": null,
    "back_seats": null
  }
]
```

---

#### PUT `/update_your_venues/{venue_id}` - Update Venue
**File**: `backend/routes/update_your_venues.py`

**Function**: `update_your_venues(venue_id: int, venue_data: VenuesSchema, db: Session, user_id: int)`

**Purpose**: Update venue details (only venue owner can update).

**Path Parameters**:
- `venue_id` (int, required) - Venue ID

**Input Schema**: Same as `/add_venues`

**Validation Steps**:
1. Query venue by ID and user_id (ownership check)
2. HTTP 404 if not found or user doesn't own it
3. Validate new status is "active" or "inactive" → HTTP 400 if invalid
4. Validate new price_per_hour > 0 → HTTP 400 if invalid
5. Validate new max_capacity > 0 → HTTP 400 if invalid
6. If max_capacity >= 55, validate seat breakdown:
   - All three sections must be specified
   - Section counts must sum to max_capacity
   → HTTP 400 if invalid
7. Sanitize inputs
8. Update venue record
9. Clear venue-related Redis cache
10. Return success message

**Error Handling**:
- **404 Not Found**: Venue not found or user doesn't own it
- **400 Bad Request**: Invalid status, price, capacity, or seat breakdown
- **500 Internal Server Error**: Database failure or sanitization error

**Response**:
```json
{
  "message": "Venue updated successfully"
}
```

**Advanced Features**:
- Ownership check prevents unauthorized updates
- Redis cache invalidation ensures fresh data
- Input sanitization prevents XSS

---

#### GET `/venue_bookings/{venue_id}` - Get Venue Bookings
**File**: `backend/routes/venue_bookings.py`

**Function**: `get_venue_bookings(venue_id: int, db: Session, user_id: int)`

**Purpose**: Retrieve all bookings for a specific venue (venue owner only).

**Path Parameters**:
- `venue_id` (int, required) - Venue ID

**Validation Steps**:
1. Query venue by ID and user_id (ownership check)
2. HTTP 404 if not found or user doesn't own it
3. Query all bookings for this venue
4. Return bookings with user details

**Error Handling**:
- **404 Not Found**: Venue not found or user doesn't own it
- **500 Internal Server Error**: Database failure

**Response**:
```json
[
  {
    "booking_id": 1,
    "event_name": "My Event",
    "host": "user123",
    "date": "2024-12-25",
    "entry_time": "18:00:00",
    "duration_hours": 3,
    "status": "confirmed"
  }
]
```

**Security Features**:
- Ownership check prevents unauthorized access to booking data

---

### Booking Endpoints

#### POST `/book_venue` - Book Venue for Event
**File**: `backend/routes/book_venue.py`

**Function**: `book_venue(booking_data: BookingInput, db: Session, user_id: int)`

**Purpose**: Book a venue for a specific date/time to host an event.

**Input Schema** (`BookingInput`):
```python
- venue_id (int, required) - Venue to book
- name_event (str, required) - Event name
- description (str, optional) - Event description
- date (str, required, format: YYYY-MM-DD) - Event date
- entry_time (str, required, format: HH:MM) - Entry time
- how_long (int, required, ge: 1) - Duration in hours
- how_many_people (int, optional, ge: 1) - Attendee limit
- front_seat_price (float, required for venues with seat sections) - Front section seat price
- middle_seat_price (float, required for venues with seat sections) - Middle section seat price
- back_seat_price (float, required for venues with seat sections) - Back section seat price
```

**Validation Steps**:
1. Verify user exists → HTTP 404 if not found
2. Check account age (5+ days) → HTTP 403 if too young
3. Verify venue exists and is active → HTTP 404 if not found
4. Check Redis if venue is already booked → HTTP 409 if booked
5. Validate booking date is in future → HTTP 400 if in past
6. Validate venue not booked by same user on same date (unique constraint) → HTTP 400 if duplicate
7. Validate booking date not within 6 days of existing booking → HTTP 400 if too soon
8. Validate entry_time matches booking date → HTTP 400 if mismatch
9. Validate total price is reasonable (dynamic calculation) → HTTP 400 if unreasonable
10. If the venue has seat sections, require all three section prices and validate reasonable ranges; otherwise reject section prices → HTTP 400 if invalid
11. Atomically lock venue in Redis with TTL = duration
12. Calculate total price (section pricing when applicable, otherwise venue price × duration)
13. Create booking record
14. Commit transaction
15. Return booking details

**Error Handling**:
- **403 Forbidden**: Account too young (< 5 days)
- **404 Not Found**: User or venue not found
- **400 Bad Request**: Invalid date, time, price, or constraint violation
- **409 Conflict**: Venue already booked (Redis) or duplicate booking
- **500 Internal Server Error**: Database failure or Redis failure

**Response**:
```json
{
  "message": "Venue booked successfully",
  "booking_id": 123,
  "event_name": "My Event",
  "booking_date": "2024-12-25",
  "entry_time": "18:00:00",
  "duration_hours": 3,
  "venue_price_per_hour": 100.0,
  "total_price": 300.0
}
```

**Advanced Features**:
- Redis atomic locking prevents double bookings
- Dynamic price validation based on venue characteristics
- Section pricing enables differentiated seat pricing
- Timezone handling for naive and aware datetimes
- Account age validation prevents spam

**Redis Locking**:
- Lock key: `venue:{venue_id}:booked`
- TTL: duration in seconds (how_long × 3600)
- Uses Redis transaction (MULTI/EXEC) for atomicity
- Automatically expires at event end time

---

#### GET `/my_bookings` - Get User's Bookings
**File**: `backend/routes/my_bookings.py`

**Function**: `get_my_bookings(db: Session, user_id: int)`

**Purpose**: Retrieve all bookings made by the authenticated user.

**Validation Steps**:
1. Query bookings where user_id matches authenticated user
2. Join with venues to get venue details
3. Return bookings with venue information

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "bookings": [
    {
      "booking_id": 1,
      "venue_name": "Grand Hall",
      "venue_location": "New York",
      "event_name": "My Event",
      "description": "...",
      "total_price": 300.0,
      "date": "2024-12-25",
      "entry_time": "18:00:00",
      "duration_hours": 3,
      "how_many_people": 100,
      "status": "confirmed",
      "venue_max_capacity": 200,
      "front_seats": 50,
      "middle_seats": 75,
      "back_seats": 75
    }
  ]
}
```

---

#### PUT `/cancel_booking/{booking_id}` - Cancel Booking
**File**: `backend/routes/cancel_booking.py`

**Function**: `cancel_booking(booking_id: int, db: Session, user_id: int)`

**Purpose**: Cancel a venue booking (only booking owner can cancel).

**Path Parameters**:
- `booking_id` (int, required) - Booking ID

**Validation Steps**:
1. Query booking by ID and user_id (ownership check)
2. HTTP 404 if not found or user doesn't own it
3. Validate status is "confirmed" → HTTP 400 if not
4. Update status to "cancelled"
5. Cascade-cancel all "booked" seat bookings for this event (status → "cancelled")
6. Clear Redis booking status and all seat locks for this booking
7. Commit transaction
8. Notify venue owner and every seat holder via WebSocket
9. Return success message

**Error Handling**:
- **404 Not Found**: Booking not found or user doesn't own it
- **400 Bad Request**: Booking not in "confirmed" status
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "message": "Booking cancelled successfully"
}
```

**Advanced Features**:
- Seat bookings are cascade-cancelled (status → "cancelled", not deleted) so rebooking works correctly
- Redis unlock makes venue immediately available for rebooking
- Atomic transaction ensures consistency

**Side Effects**:
- All "booked" seat bookings for this event are set to "cancelled"
- Redis seat locks for this booking are released
- Venue becomes immediately available for new bookings
- WebSocket notifications sent to the venue owner and all seat holders

---

#### PUT `/update_event/{booking_id}` - Update Event Details
**File**: `backend/routes/update_event.py`

**Function**: `update_event(booking_id: int, event_data: UpdateEventInput, db: Session, user_id: int)`

**Purpose**: Update event name, description, or attendee limit (only event host can update).

**Path Parameters**:
- `booking_id` (int, required) - Booking ID

**Input Schema** (`UpdateEventInput`):
```python
- name_event (str, optional) - New event name
- description (str, optional) - New event description
- how_many_people (int, optional, ge: 1) - New attendee limit
```

**Validation Steps**:
1. Query booking by ID and user_id (ownership check)
2. HTTP 404 if not found or user doesn't own it
3. Validate status is "confirmed" → HTTP 400 if not
4. Sanitize inputs (name_event, description) → HTTP 400 if invalid
5. If updating name_event, apply update
6. If updating description, apply update
7. If updating how_many_people:
   - Count current booked seats
   - Validate new limit >= current seats → HTTP 400 if too low
   - Apply update
8. Commit transaction
9. Return success message

**Error Handling**:
- **404 Not Found**: Booking not found or user doesn't own it
- **400 Bad Request**: Invalid status, input sanitization failure, or attendee limit too low
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "message": "Event updated successfully"
}
```

**Advanced Features**:
- Input sanitization prevents XSS attacks
- Attendee limit validation prevents overbooking
- Date/time cannot be changed (prevents concurrency issues)
- Seat bookings remain valid after event update

**Business Rules**:
- Event date/time cannot be changed once booked (prevents conflicts with seat bookings)
- Attendee limit cannot be reduced below current seat bookings
- Only confirmed events can be updated

---

### Event Endpoints

#### GET `/explore_events` - Browse All Events
**File**: `backend/routes/explore_events.py`

**Function**: `explore_events(db: Session, user_id: int)`

**Purpose**: Browse all events hosted by other users (excluding user's own events).

**Validation Steps**:
1. Query bookings with:
   - Status = "confirmed"
   - Venue status = "active"
   - Booking user_id != authenticated user_id (show other users' events)
2. Join with venues and users
3. Calculate is_upcoming (booking.date >= today)
4. Return events with venue and host details

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "events": [
    {
      "event_id": 1,
      "event_name": "Concert",
      "venue_name": "Grand Hall",
      "venue_location": "New York",
      "venue_capacity": 200,
      "host_name": "john_doe",
      "date": "2024-12-25",
      "entry_time": "18:00:00",
      "duration_hours": 3,
      "is_upcoming": true,
      "status": "confirmed"
    }
  ]
}
```

**Business Rules**:
- Excludes user's own events (to browse others' events)
- Only shows confirmed events on active venues
- Includes is_upcoming flag for frontend filtering

---

#### GET `/explore_events/upcoming` - Get Upcoming Events
**File**: `backend/routes/explore_events.py`

**Function**: `explore_events_upcoming(db: Session, user_id: int)`

**Purpose**: Retrieve only upcoming events (events in the future).

**Validation Steps**:
1. Query bookings with:
   - Status = "confirmed"
   - Venue status = "active"
   - Booking user_id != authenticated user_id
   - Booking.date >= today
2. Join with venues and users
3. Return events with venue and host details

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**: Same as `/explore_events` but only upcoming events

---

#### GET `/explore_events/past` - Get Past Events
**File**: `backend/routes/explore_events.py`

**Function**: `explore_events_past(db: Session, user_id: int)`

**Purpose**: Retrieve only past events (events that have ended).

**Validation Steps**:
1. Query bookings with:
   - Status = "confirmed"
   - Venue status = "active"
   - Booking user_id != authenticated user_id
   - Booking.date < today
2. Join with venues and users
3. Return events with venue and host details

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**: Same as `/explore_events` but only past events

---

### Seat Booking Endpoints

#### POST `/book_seat` - Book a Seat
**File**: `backend/routes/book_seat.py`

**Function**: `book_seat(seat_data: SeatBookingInput, db: Session, user_id: int)`

**Purpose**: Book a specific seat for an event with full validation and Redis locking.

**Input Schema** (`SeatBookingInput`):
```python
- book_id (int, required) - Booking ID
- seat_number (int, required, ge: 1) - Seat number
- seat_section (str, required) - Section: "front", "middle", or "back"
- seat_price (float, optional) - Seat price (if not provided, derived from booking)
```

**Validation Steps** (13 steps total):
1. **Verify user exists** → HTTP 404 if not found
2. **Check account age** (TEMPORARILY DISABLED FOR TESTING) → HTTP 403 if too young
3. **Verify booking exists and is confirmed** → HTTP 404 if not found, HTTP 400 if not confirmed
4. **Validate event is not in the past** → HTTP 400 if event ended
   - Handle timezone (naive vs aware datetimes)
   - Calculate event_end_time = booking.date + booking.how_long
   - Compare with current UTC time
5. **Verify venue exists** → HTTP 404 if not found
6. **Validate venue has seat breakdown** (max_capacity >= 55) → HTTP 400 if not
7. **Validate venue has requested section** → HTTP 400 if section not configured
8. **Validate seat number within section capacity** → HTTP 400 if exceeds capacity
9. **Check if seat already booked in database** → HTTP 409 if already booked
10. **Check attendee limit** → HTTP 400 if limit exceeded
11. **Atomically lock seat in Redis** → HTTP 409 if locked by another user
    - Lock key: `seat:{book_id}:{section}:{number}`
    - TTL: expires at event end time
    - Uses Redis SETNX for atomicity
12. **Determine seat price** (if not provided):
    - Check booking section pricing (front_seat_price, middle_seat_price, back_seat_price)
    - Default to 0.0 if no pricing set
13. **Create seat booking (atomic transaction)**:
    - If a cancelled row exists for this seat, reactivate it (status → "booked", clear cancelled_at) — preserves `participant_id` and satisfies the unique constraint
    - Otherwise insert a new SeatBooking record
    - Commit transaction
    - On IntegrityError (duplicate): rollback, unlock Redis, HTTP 409
    - On Exception: rollback, unlock Redis, HTTP 500
14. **Notify** the booker and the event host via WebSocket (`seat_booked`)

**Error Handling**:
- **403 Forbidden**: Account too young (< 5 days)
- **404 Not Found**: User, booking, or venue not found
- **400 Bad Request**: Invalid booking status, past event, venue capacity, section, seat number, or attendee limit
- **409 Conflict**: Seat already booked (DB or Redis)
- **500 Internal Server Error**: Database failure, Redis failure, or unexpected error

**Response**:
```json
{
  "message": "Seat booked successfully",
  "participant_id": 456,
  "book_id": 123,
  "seat_number": 5,
  "seat_section": "front",
  "seat_price": 50.0,
  "expires_at": "2024-12-25T21:00:00+00:00",
  "booked_at": "2024-12-01T10:00:00+00:00"
}
```

**Advanced Features**:
- Redis atomic locking prevents race conditions
- Timezone handling for naive and aware datetimes
- Database unique constraint as backup to Redis
- Automatic seat price derivation from booking
- Attendee limit validation prevents overbooking
- Transaction rollback on failure with Redis cleanup

**Redis Locking Details**:
- Lock key format: `seat:{book_id}:{seat_section}:{seat_number}`
- TTL calculated as: (event_end_time - current_time) in seconds
- Uses Redis SETNX for atomic "set if not exists"
- Automatically expires at event end time
- Unlocked on cancellation or transaction failure

**Concurrency Protection**:
- **Redis layer**: SETNX prevents concurrent booking of same seat
- **Database layer**: Unique constraint on (book_id, seat_number, seat_section)
- **Transaction layer**: Atomic commit with rollback on failure
- **Timezone handling**: Both naive and aware datetimes supported

---

#### GET `/event_seats/{book_id}` - Get Event Seats
**File**: `backend/routes/get_event_seats.py`

**Function**: `get_event_seats(book_id: int, db: Session, user_id: int)`

**Purpose**: Retrieve all seat bookings for a specific event with venue information.

**Path Parameters**:
- `book_id` (int, required) - Booking ID

**Validation Steps**:
1. Query booking by ID → HTTP 404 if not found
2. Query venue by venue_id → HTTP 404 if not found
3. Query all seat bookings for this booking
4. For each seat, query user to get username
5. Return:
   - Event info (name, venue, date, time, duration, section prices)
   - Total seats booked count
   - All seat bookings with user details

**Error Handling**:
- **404 Not Found**: Booking or venue not found
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "book_id": 123,
  "event_name": "My Event",
  "total_seats_booked": 5,
  "seat_bookings": [
    {
      "participant_id": 456,
      "seat_number": 5,
      "seat_section": "front",
      "seat_price": 50.0,
      "status": "booked",
      "booked_by": "john_doe",
      "booked_at": "2024-12-01T10:00:00+00:00",
      "expires_at": "2024-12-25T21:00:00+00:00"
    }
  ],
  "event_info": {
    "event_name": "My Event",
    "venue_name": "Grand Hall",
    "venue_max_capacity": 200,
    "front_seats": 50,
    "middle_seats": 75,
    "back_seats": 75,
    "date": "2024-12-25",
    "entry_time": "2024-12-25 18:00:00",
    "duration_hours": 3,
    "front_seat_price": 50.0,
    "middle_seat_price": 30.0,
    "back_seat_price": 20.0
  }
}
```

**Advanced Features**:
- Returns section pricing for frontend price display
- Includes venue seat breakdown for seat map rendering
- Shows booked_by username for seat ownership tracking

---

#### GET `/my_seat_bookings` - Get User's Seat Bookings
**File**: `backend/routes/get_my_seat_bookings.py`

**Function**: `get_my_seat_bookings(db: Session, user_id: int)`

**Purpose**: Retrieve all seat bookings made by the authenticated user.

**Validation Steps**:
1. Query seat bookings where user_id matches authenticated user
2. Join with bookings to get event details
3. Join with venues to get venue details
4. Return seat bookings with event and venue information

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "seat_bookings": [
    {
      "participant_id": 456,
      "book_id": 123,
      "event_name": "My Event",
      "venue_name": "Grand Hall",
      "seat_number": 5,
      "seat_section": "front",
      "seat_price": 50.0,
      "status": "booked",
      "event_date": "2024-12-25",
      "entry_time": "2024-12-25 18:00:00",
      "booked_at": "2024-12-01T10:00:00+00:00",
      "expires_at": "2024-12-25T21:00:00+00:00"
    }
  ]
}
```

---

#### PUT `/cancel_seat_booking/{participant_id}` - Cancel Seat Booking
**File**: `backend/routes/cancel_seat_booking.py`

**Function**: `cancel_seat_booking(participant_id: int, db: Session, user_id: int)`

**Purpose**: Cancel a seat booking (only seat owner can cancel).

**Path Parameters**:
- `participant_id` (int, required) - Seat booking ID

**Validation Steps**:
1. Query seat booking by ID and user_id (ownership check)
2. HTTP 404 if not found or user doesn't own it
3. Validate status is "booked" → HTTP 400 if not
4. Update status to "cancelled"
5. Set cancelled_at timestamp
6. Commit transaction
7. Unlock seat in Redis
8. Return success message

**Error Handling**:
- **404 Not Found**: Seat booking not found or user doesn't own it
- **400 Bad Request**: Seat booking not in "booked" status
- **500 Internal Server Error**: Database failure or Redis failure

**Response**:
```json
{
  "message": "Seat booking cancelled successfully"
}
```

**Advanced Features**:
- Redis unlock makes seat immediately available for rebooking
- Cancelled_at timestamp enables audit trail
- Atomic transaction ensures consistency

**Side Effects**:
- Redis lock for this seat is released (key normalized via `seat_section.value` — fixes the enum-key bug that left locks stuck)
- Seat becomes immediately available for other users to book — a cancelled row is reactivated on rebook
- Event host receives a `seat_cancelled` WebSocket notification

---

#### PUT `/replace_seat/{participant_id}` - Replace Seat (Atomic Operation)
**File**: `backend/routes/replace_seat.py`

**Function**: `replace_seat(participant_id: int, seat_data: dict, db: Session, user_id: int)`

**Purpose**: Replace a booked seat with a different seat in a single atomic transaction.

**Path Parameters**:
- `participant_id` (int, required) - Current seat booking ID

**Input Schema** (dict):
```python
- seat_section (str, required) - New section: "front", "middle", or "back"
- seat_number (int, required, ge: 1) - New seat number
- seat_price (float, optional) - New seat price (if not provided, derived from booking)
```

**Validation Steps** (13 steps total):
1. **Verify user owns current seat booking** → HTTP 404 if not found
2. **Validate current seat status is "booked"** → HTTP 400 if not
3. **Get booking and venue details** → HTTP 404 if not found
4. **Validate venue has seat breakdown** (max_capacity >= 55) → HTTP 400 if not
5. **Validate new seat section** → HTTP 400 if invalid
6. **Validate new seat number** → HTTP 400 if invalid
7. **Validate venue has new section** → HTTP 400 if not configured
8. **Validate new seat within section capacity** → HTTP 400 if exceeds
9. **Check if new seat already booked** → HTTP 409 if already booked
10. **Calculate event end time** (timezone-aware)
11. **Atomic transaction: cancel old + book new**:
    - Unlock old seat in Redis
    - Mark old seat as cancelled with cancelled_at timestamp
    - Lock new seat in Redis → HTTP 409 if locked by another user
    - Determine seat price (if not provided, derive from booking)
    - Create new seat booking
    - Commit transaction
12. **On HTTPException (409)**:
    - Rollback transaction
    - Re-lock old seat in Redis (restore state)
    - Re-raise exception
13. **On Exception**:
    - Rollback transaction
    - Log error
    - HTTP 500

**Error Handling**:
- **404 Not Found**: Seat booking, booking, or venue not found
- **400 Bad Request**: Invalid status, section, number, or capacity
- **409 Conflict**: New seat already booked or locked by another user
- **500 Internal Server Error**: Database failure or Redis failure

**Response**:
```json
{
  "message": "Seat replaced successfully",
  "old_participant_id": 456,
  "new_participant_id": 789,
  "old_seat": "5 (front)",
  "new_seat": "10 (middle)",
  "seat_price": 30.0
}
```

**Advanced Features**:
- **Atomic transaction**: Both cancel and book in single transaction
- **State restoration**: If transaction fails, old seat is re-locked
- **Redis coordination**: Old seat unlocked only after new seat locked
- **Price derivation**: Automatically uses booking section pricing
- **Timezone handling**: Supports both naive and aware datetimes

**Concurrency Protection**:
- **Redis layer**: New seat locked before old seat unlocked
- **Database layer**: Unique constraint prevents duplicate
- **Transaction layer**: Atomic commit ensures all-or-nothing
- **Rollback protection**: Failed transactions restore original state

**Failure Scenarios Handled**:
1. **New seat already booked**: HTTP 409, old seat remains booked
2. **New seat locked by another user**: HTTP 409, old seat remains booked
3. **Database constraint violation**: Rollback, old seat re-locked
4. **Redis failure**: Database rollback, old seat re-locked
5. **Any unexpected error**: Rollback, old seat re-locked, HTTP 500

---

### Utility Endpoints

#### GET `/health` - Health Check
**File**: `backend/routes/health_check.py`

**Function**: `health_check()`

**Purpose**: Simple health check endpoint for monitoring.

**Validation Steps**: None

**Error Handling**: None (always succeeds)

**Response**:
```json
{
  "status": "ok"
}
```

**Use Cases**:
- Load balancer health checks
- Container orchestration readiness probes
- Monitoring system pings

---

#### POST `/refresh_db` - Refresh Database (Admin Utility)
**File**: `backend/routes/refresh_db.py`

**Function**: `refresh_db(db: Session)`

**Purpose**: Recreate all database tables (admin utility for development/testing).

**Validation Steps**:
1. Drop all existing tables
2. Create all tables from models
3. Return success message

**Error Handling**:
- **500 Internal Server Error**: Database failure

**Response**:
```json
{
  "message": "Database refreshed successfully"
}
```

**⚠️ WARNING**: This deletes all data! Only use in development/testing.

---

### WebSocket Endpoints

#### WS `/ws/notifications` - Real-Time Notifications
**File**: `backend/routes/ws_notifications.py`

**Purpose**: Push real-time notifications to the authenticated user (seat booked, seat cancelled, seat replaced, venue booked, booking cancelled).

**Authentication**: JWT/session cookie (same auth cookie as REST endpoints). Unauthenticated connections are closed with code `4401`. The frontend `js/notifications.js` handles reconnect with backoff.

**Protocol**:
- Client connects to `ws://<host>/ws/notifications`
- Server sends JSON messages: `{"type": "...", "title": "...", "message": "...", "url": "...", "timestamp": "..."}`
- Server sends periodic ping frames; client responds with pong
- Notification types: `booking_confirmed`, `venue_booking`, `seat_booked`, `seat_cancelled`, `seat_replaced`, `booking_cancelled`

**Load-Balancer Safe Design** (`backend/notifications.py`):
- `notify_user(user_id, payload)` publishes to Redis channel `notify:user:{user_id}`
- Every app instance runs an async pub/sub listener that fans messages out to its **local** connected sockets
- Works behind a load balancer with **no sticky sessions** — the user's socket may live on any instance
- Falls back to local-only delivery if Redis is unavailable

**Emitted on**:
| Route | Recipient(s) | Type |
|---|---|---|
| `POST /book_venue` | Booker + venue owner | `booking_confirmed` / `venue_booking` |
| `POST /book_seat` | Booker + event host | `seat_booked` |
| `PUT /cancel_seat_booking` | Event host | `seat_cancelled` |
| `PUT /replace_seat` | Seat owner + event host | `seat_replaced` |
| `PUT /cancel_booking` | Venue owner + all seat holders | `booking_cancelled` |

---

## 🔐 Security Features

### Authentication Security
1. **Password Hashing**:
   - Uses bcrypt with automatic salt generation
   - Salt is random and unique per password
   - Prevents rainbow table attacks
   - Stored in `hash_password` field

2. **Session Management**:
   - HTTP-only cookies prevent XSS token theft
   - Same-site cookie policy prevents CSRF attacks
   - Session token stored in database (not cookie)
   - Cookie contains only user_id reference

3. **Password Verification**:
   - Bcrypt verify prevents timing attacks
   - Constant-time comparison
   - Prevents brute force enumeration

### Input Validation Security
1. **Pydantic Schema Validation**:
   - Automatic type conversion
   - Field validation (min, max, regex)
   - Required field enforcement
   - Prevents injection attacks

2. **Input Sanitization**:
   - HTML/Script tag removal (XSS prevention)
   - SQL injection prevention via ORM
   - Length limits prevent DoS attacks
   - Character whitelist/blacklist

3. **Safe DOM Manipulation**:
   - Frontend uses safe DOM builder (no innerHTML)
   - All text goes through text nodes
   - Prevents XSS attacks in frontend

### Rate Limiting
1. **Redis-based Rate Limiting**:
   - Per-IP rate limits
   - Per-endpoint rate limits
   - Configurable time windows
   - Graceful degradation if Redis unavailable

2. **Database Fallback**:
   - If Redis unavailable, uses database-based limiting
   - Prevents abuse even without Redis

### Concurrency Security
1. **Redis Atomic Locking**:
   - SETNX for atomic "set if not exists"
   - TTL prevents permanent locks
   - Pipeline transactions for multi-step operations
   - Automatic expiration

2. **Database Constraints**:
   - Unique constraints prevent duplicates
   - Foreign keys ensure referential integrity
   - CASCADE delete maintains consistency
   - Check constraints enforce business rules

3. **Transaction Safety**:
   - All modifications in transactions
   - Rollback on any failure
   - Redis cleanup on rollback
   - State restoration on failure

---

## 🔄 Redis Locking Mechanisms

### Venue Locking
**Purpose**: Prevent double booking of same venue

**Lock Key**: `venue:{venue_id}:booked`

**Locking Process**:
1. Check if key exists (venue already booked)
2. If not exists, set key with TTL = duration in seconds
3. Use Redis pipeline (MULTI/EXEC) for atomicity
4. If key existed during check, rollback and return false

**TTL Calculation**: `duration_hours × 3600` seconds

**Unlocking**: Manual unlock on cancellation or automatic expiration at event end

**Stale-Lock Recovery**:
- If the atomic venue lock fails, `book_venue` checks whether the venue has **any** confirmed bookings — if none, the Redis lock is orphaned (left by a cancelled booking or a crash), so it is cleared and the booking retried once

**Failure Handling**:
- If Redis down, allow booking (fail open)
- Relies on database unique constraint as backup

### Seat Locking
**Purpose**: Prevent double booking of same seat

**Lock Key**: `seat:{book_id}:{seat_section}:{seat_number}`

**Locking Process**:
1. Calculate TTL = (event_end_time - current_time) in seconds
2. Use SETNX for atomic "set if not exists"
3. If set succeeded, set expiration
4. Return true if locked, false if already locked

**TTL Calculation**: 
```python
event_end_time = booking.date + timedelta(hours=booking.how_long)
ttl_seconds = (event_end_time - datetime.now(timezone.utc)).total_seconds()
```

**Unlocking**: Manual unlock on cancellation or automatic expiration at event end

**Lock Value & Stale Recovery**:
- Lock values store `user_id:unix_timestamp` so locks have an age; `unlock_seat` verifies ownership via the `user_id` prefix (backward compatible with old values)
- `is_seat_lock_stale()` reports locks older than 120s; `book_seat`/`replace_seat` force-clear a stale lock (`force_unlock_seat`) and retry **once** when the DB shows the seat free — self-heals locks orphaned by crashes
- `seat_section` is normalized via `.value` before building keys — SQLAlchemy enums stringify as `SeatSection.MIDDLE`, which previously produced keys that never matched on unlock (root cause of "cancelled seats stay busy")

**Failure Handling**:
- If Redis down, allow booking (fail open)
- Relies on database unique constraint as backup
- Cancelled `seat_bookings` rows are **reactivated** (not duplicated) on rebook, preserving `participant_id`

### Seat Replacement Locking
**Purpose**: Atomically replace seat without conflicts

**Locking Process**:
1. Unlock old seat in Redis
2. Mark old seat as cancelled in database
3. Lock new seat in Redis (SETNX)
4. If new seat locked successfully, create new booking
5. If new seat lock fails, re-lock old seat
6. Commit transaction

**State Restoration**:
- On transaction failure, old seat is re-locked
- Ensures user doesn't lose their seat if replacement fails
- Prevents race conditions during replacement

---

## 📊 Error Handling Scenarios

### Venue Booking Errors

#### 1. Account Too Young
**Error**: `403 Forbidden - Your account must be at least 5 days old to book venues. X day(s) remaining.`

**Cause**: User account created less than 5 days ago

**Solution**: Wait until account is 5 days old or use test user setup script

---

#### 2. Venue Already Booked
**Error**: `409 Conflict - Venue is currently booked and unavailable`

**Cause**: Redis lock exists for this venue (someone else is booking it)

**Solution**: Wait a few seconds and try again, or choose a different date

---

#### 3. Duplicate Booking
**Error**: `400 Bad Request - You have already booked this venue on this date`

**Cause**: Unique constraint violation (same user, same venue, same date)

**Solution**: Choose a different date or wait 6 days before rebooking

---

#### 4. Rebooking Too Soon
**Error**: `400 Bad Request - You must wait 6 days before rebooking the same venue`

**Cause**: Last booking was less than 6 days ago

**Solution**: Wait 6 days from last booking date

---

#### 5. Invalid Date/Time
**Error**: `400 Bad Request - Booking date must be in the future`

**Cause**: Booking date is in the past

**Solution**: Choose a future date

---

#### 6. Price Too High
**Error**: `400 Bad Request - Total price ($X) exceeds maximum reasonable limit ($Y)`

**Cause**: Calculated price exceeds dynamic limit based on venue characteristics

**Solution**: Reduce duration or choose a different venue

---

### Seat Booking Errors

#### 1. Venue No Seat Breakdown
**Error**: `400 Bad Request - Seat booking is only available for venues with 55+ capacity`

**Cause**: Venue has max_capacity < 55

**Solution**: Choose a venue with 55+ capacity

---

#### 2. Section Not Configured
**Error**: `400 Bad Request - Venue does not have front seat section configured`

**Cause**: Venue doesn't have the requested seat section

**Solution**: Choose a different section or a venue with proper seat breakdown

---

#### 3. Seat Number Invalid
**Error**: `400 Bad Request - Seat number X exceeds front section capacity (Y seats)`

**Cause**: Seat number exceeds section capacity

**Solution**: Choose a seat number within section capacity

---

#### 4. Seat Already Booked
**Error**: `409 Conflict - Seat X in front section is already booked for this event`

**Cause**: Database unique constraint violation (seat already booked)

**Solution**: Choose a different seat

---

#### 5. Seat Locked by Another User
**Error**: `409 Conflict - Seat X in front section is currently being booked by another user. Please try again.`

**Cause**: Redis lock exists (someone else is booking this seat)

**Solution**: Wait a few seconds and try again

---

#### 6. Past Event
**Error**: `400 Bad Request - Cannot book seat for a past event. Event ended on [date]`

**Cause**: Event end time is in the past

**Solution**: Cannot book seats for past events

---

#### 7. Attendee Limit Exceeded
**Error**: `400 Bad Request - This event has reached its attendee limit (X people)`

**Cause**: Current seat bookings >= attendee limit

**Solution**: Event is fully booked

---

### Seat Replacement Errors

#### 1. Seat Not Found
**Error**: `404 Not Found - Seat booking not found`

**Cause**: Participant ID doesn't exist or user doesn't own it

**Solution**: Verify you own this seat booking

---

#### 2. Invalid Status
**Error**: `400 Bad Request - Cannot replace seat with status 'cancelled'`

**Cause**: Seat is not in "booked" status

**Solution**: Can only replace booked seats

---

#### 3. New Seat Already Booked
**Error**: `409 Conflict - Seat X in middle section is already booked for this event`

**Cause**: New seat is already booked by someone else

**Solution**: Choose a different seat

---

#### 4. New Seat Locked
**Error**: `409 Conflict - Seat X in middle section is currently being booked by another user. Please try again.`

**Cause**: Redis lock exists on new seat

**Solution**: Wait a few seconds and try again

---

### General Errors

#### 1. Database Connection Failed
**Error**: `500 Internal Server Error - Failed to connect to database`

**Cause**: Database file is locked, corrupted, or missing

**Solution**: Check if another instance is running, or recreate database

---

#### 2. Redis Connection Failed
**Error**: Warning in logs: `Redis connection failed, caching disabled`

**Cause**: Redis server not running or unreachable

**Solution**: Start Redis server or continue without Redis (degraded mode)

---

#### 3. Timezone Mismatch
**Error**: `TypeError: can't compare offset-naive and offset-aware datetimes`

**Cause**: Mixing naive and timezone-aware datetimes

**Solution**: All datetime comparisons now handle both types correctly

---

## 🧪 Testing

### Running Tests
```bash
# Run all tests
python -m pytest tests/

# Run specific test file
python -m pytest tests/business_logic_tests.py

# Run with verbose output
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=backend --cov-report=html
```

### Test Scripts
```bash
# Create test user (30 days old)
python others/setup_test_user.py

# Recreate database (fresh start)
python others/recreate_database.py

# Simple integration test (10 bots, all routes)
python others/simple_com_test.py

# Stress test for seat booking (80 bots, 160 venues, 160 bookings, 640 seats)
python others/stress_test_seats.py

# Debug seat booking
python others/test_seat_debug.py

# Check database counts
python others/verify_counts.py

# Update booking prices in database
python others/update_booking_prices.py
```

### Test Coverage

#### Business Logic Tests (60+ tests)
- Venue booking validation
- Seat booking validation
- Account age enforcement
- Price calculation
- Section breakdown validation
- Concurrency scenarios
- Edge cases

#### Concurrency Tests
- Redis locking correctness
- Concurrent venue booking
- Concurrent seat booking
- Race condition prevention
- Transaction rollback

#### Database Integrity Tests
- Schema validation
- Constraint enforcement
- Cascade delete verification
- Foreign key integrity
- Unique constraint testing

#### Security Tests
- Input sanitization
- SQL injection prevention
- XSS prevention
- Authentication bypass attempts
- Authorization checks

---

## 🔒 Business Rules - Complete Reference

### Venue Booking Rules

1. **Account Age Requirement**
   - User must be 5+ days old to book a venue
   - Calculated from `user.created_at` to current time
   - Error: `403 Forbidden - Your account must be at least 5 days old`

2. **Redis Locking**
   - Venues are locked during booking to prevent double bookings
   - Lock key: `venue:{venue_id}:booked`
   - TTL: duration in seconds (how_long × 3600)
   - Automatically expires at event end time

3. **Rebooking Limit**
   - Same venue cannot be rebooked within 6 days
   - Enforced by database query on existing bookings
   - Error: `400 Bad Request - You must wait 6 days before rebooking`

4. **Date Validation**
   - Booking date must be in the future
   - Entry time must match booking date
   - Error: `400 Bad Request - Booking date must be in the future`

5. **Price Validation**
   - Total price must be within reasonable limits
   - Dynamically calculated based on venue price per hour × duration
   - Error: `400 Bad Request - Total price exceeds maximum reasonable limit`

6. **Section Pricing**
   - Venues with 55+ capacity must specify seat breakdowns
   - All three sections (front, middle, back) must be specified
   - Section counts must sum exactly to max_capacity
   - Error: `400 Bad Request - Section breakdown required for 55+ capacity`

7. **Unique Constraint**
   - Same user cannot book same venue on same date
   - Enforced by database unique constraint
   - Error: `400 Bad Request - You have already booked this venue on this date`

### Seat Booking Rules

1. **Venue Capacity Requirement**
   - Only venues with 55+ capacity support seat booking
   - Error: `400 Bad Request - Seat booking is only available for venues with 55+ capacity`

2. **Section Configuration**
   - Venue must have the requested seat section configured
   - Error: `400 Bad Request - Venue does not have front seat section configured`

3. **Seat Capacity Validation**
   - Seat number must be within section capacity
   - Error: `400 Bad Request - Seat number X exceeds front section capacity (Y seats)`

4. **Event Status**
   - Only confirmed events can have seat bookings
   - Error: `400 Bad Request - Cannot book seat for a booking with status 'cancelled'`

5. **Past Event Prevention**
   - Cannot book seats for events that have ended
   - Error: `400 Bad Request - Cannot book seat for a past event`

6. **Duplicate Prevention (Redis)**
   - Redis SETNX prevents concurrent booking of same seat
   - Lock key: `seat:{book_id}:{section}:{number}`
   - Error: `409 Conflict - Seat is currently being booked by another user`

7. **Duplicate Prevention (Database)**
   - Database unique constraint on (book_id, seat_number, seat_section)
   - Error: `409 Conflict - Seat is already booked for this event`

8. **Attendee Limit**
   - Cannot exceed booking's attendee limit
   - Checked before allowing seat booking
   - Error: `400 Bad Request - This event has reached its attendee limit`

9. **Expiration**
   - Seat bookings expire at event end time
   - Stored in `expires_at` field
   - Redis lock automatically expires at same time

10. **Account Age** (TEMPORARILY DISABLED FOR TESTING)
    - User must be 5+ days old to book seats
    - Same as venue booking requirement
    - Error: `403 Forbidden - Your account must be at least 5 days old`

### Event Update Rules

1. **Ownership**
   - Only event host (user who booked venue) can update event
   - Checked via booking.user_id
   - Error: `404 Not Found - Booking not found or you don't own it`

2. **Status**
   - Only confirmed events can be updated
   - Error: `400 Bad Request - Cannot update event with status 'cancelled'`

3. **Date/Time Immutability**
   - Cannot change event date/time once booked
   - Prevents concurrency issues with seat bookings
   - Fields are read-only in update schema

4. **Attendee Limit**
   - Cannot reduce attendee limit below current seat bookings
   - Validates against current booked seat count
   - Error: `400 Bad Request - Cannot reduce attendee limit to X. Y seats are already booked`

### Seat Replacement Rules

1. **Ownership**
   - Only seat owner can replace their seat
   - Checked via seat_booking.user_id
   - Error: `404 Not Found - Seat booking not found`

2. **Status**
   - Only booked seats can be replaced
   - Error: `400 Bad Request - Cannot replace seat with status 'cancelled'`

3. **Venue Capacity**
   - Venue must have 55+ capacity
   - Error: `400 Bad Request - This venue does not support seat booking`

4. **Seat Availability**
   - New seat must not be already booked
   - Checked in database before locking
   - Error: `409 Conflict - Seat is already booked for this event`

5. **Atomic Operation**
   - Cancel old seat + book new seat in single transaction
   - Old seat unlocked only after new seat locked
   - If transaction fails, old seat is re-locked
   - Ensures user never loses their seat if replacement fails

---

## 🎨 Frontend Pages - Detailed Guide

### Authentication Pages

#### login.html
**Purpose**: User login form

**Features**:
- Email and password inputs
- Validation on submit
- Error message display
- Redirect to home on success

**JavaScript**: `auth.js` handles login API call

---

#### register.html
**Purpose**: User registration form

**Features**:
- Email, username, password inputs
- Email uniqueness validation
- Username uniqueness validation
- Password strength indication
- Error message display
- Redirect to home on success

**JavaScript**: `auth.js` handles registration API call

---

### Venue Pages

#### index.html (Home)
**Purpose**: Browse and search venues

**Features**:
- Search by name, location, description
- Filter by category
- Filter by price range
- Pagination (previous/next)
- Venue cards with details
- "View details" button
- "Book venue" button

**JavaScript**: `venues.js` handles search, filtering, pagination

---

#### venue.html
**Purpose**: View venue details and book it

**Features**:
- Venue information display
- Seat breakdown (front/middle/back)
- Booking form with:
  - Event name
  - Description
  - Date picker
  - Time picker
  - Duration input
  - Attendee limit
  - Section pricing (for 55+ venues)
- Price estimate display
- "View venue details" link

**JavaScript**: `venues.js` loads venue data, `bookings.js` handles booking form

---

#### venue-detail.html
**Purpose**: View venue details and upcoming events

**Features**:
- Venue information display
- Seat breakdown
- Upcoming events at this venue
- Event host information
- Event dates and times

**JavaScript**: `venues.js` loads venue data and bookings

---

#### my-venues.html
**Purpose**: Manage user's venues

**Features**:
- List of all user's venues
- Venue status badges
- "Update venue" button
- "View bookings" button
- Add new venue link

**JavaScript**: `venues.js` loads user's venues

---

### Event Pages

#### explore-events.html
**Purpose**: Browse events hosted by other users

**Features**:
- Search bar (event name, venue, location, host, description)
- Filter bar: category, location, date, min/max price per hour
- Facet metadata on cards (category, date, location) — clicking a facet filters the list and syncs the URL (`?location=`, `?category=`, `?q=`, etc.)
- Fully clickable event cards → `event-detail.html?booking_id=...`
- Upcoming/past/all event tabs
- Live result count and "Clear filters" empty state

**JavaScript**: `events.js` loads events once, caches them, and filters client-side across all tabs

---

#### my-bookings.html
**Purpose**: View user's bookings

**Features**:
- List of all user's bookings
- Booking status badges
- Event details
- "Update event" button
- "Cancel booking" button
- "View seats" button (for 55+ venues)
- "Book seats" button (for 55+ venues)

**JavaScript**: `bookings.js` loads bookings, handles actions

---

#### update-event.html
**Purpose**: Update event details

**Features**:
- Event name input
- Description textarea
- Attendee limit input
- Validation on submit
- Error message display

**JavaScript**: `bookings.js` handles update form and API call

---

### Seat Booking Pages

#### book-seats.html
**Purpose**: Book seats with visual seat map

**Features**:
- Event information display
- Section tabs (Front/Middle/Back)
- Visual seat map grid:
  - Green = available
  - Red = booked
  - Yellow highlight = selected
- Seat legend
- Selected seat info with price
- "Book seat" button
- Error message display

**JavaScript**: `seats.js` handles seat map rendering, selection, booking

---

#### event-seats.html
**Purpose**: View booked seats for an event

**Features**:
- Event information display
- Seats grouped by section
- Seat booking status badges
- Booked by username
- Seat price
- Booking timestamp
- Expiration timestamp

**JavaScript**: `seats.js` loads event seats and displays them

---

#### my-seat-bookings.html
**Purpose**: View user's seat bookings

**Features**:
- List of all user's seat bookings
- Event and venue information
- Seat section and number
- Seat price
- Booking status
- "Replace seat" button (for booked seats)
- "Cancel seat" button (for booked seats)

**JavaScript**: `seats.js` loads user's seat bookings, handles actions

---

#### event-detail.html
**Purpose**: View full details for a single event

**Features**:
- Event name, description, host, venue, date/time, duration, attendee limit, pricing breakdown
- Status badges (CONFIRMED/CANCELLED, UPCOMING/PAST)
- Drill-down links: location/category/date → filtered `explore-events.html`
- Seat summary including cancelled seats
- Contextual actions: Update event, Cancel booking, View seats, Book seats

**JavaScript**: `event-detail.js` loads `GET /event_seats/{book_id}` and booking data

---

#### All authenticated pages
**Purpose**: Real-time notifications

**Features**:
- Notification bell in the nav with unread badge
- Dropdown panel with notification history
- Auto-dismissing toasts; clicking a toast navigates to the related page
- WebSocket client (`js/notifications.js`) with 5s reconnect backoff; stops retrying on auth close (4401)

---

## 🐛 Troubleshooting Guide

### Redis Connection Issues

**Symptom**: Warning in logs: `Redis connection failed, caching disabled`

**Cause**: Redis server not running or unreachable

**Solutions**:
1. Start Redis server: `redis-server`
2. Check Redis is running: `redis-cli ping` (should return PONG)
3. Check Redis port: `redis-cli -p 6379 ping`
4. Application will run in degraded mode without Redis

**Impact**: 
- Caching disabled (slower performance)
- Venue locking disabled (relies on database constraints)
- Seat locking disabled (relies on database constraints)

---

### Database Issues

**Symptom**: `sqlite3.OperationalError: no such table: venues`

**Cause**: Database tables not created

**Solution**:
```bash
python others/recreate_database.py
```

---

**Symptom**: `sqlite3.OperationalError: database is locked`

**Cause**: Another process is using the database

**Solutions**:
1. Stop all running instances of the application
2. Delete `ticketmaster.db-journal` file
3. Restart application

---

### Account Age Issues

**Symptom**: `403 Forbidden - Your account must be at least 5 days old`

**Cause**: Account created less than 5 days ago

**Solutions**:
1. Wait until account is 5 days old
2. Use test user setup script: `python others/setup_test_user.py`
3. Temporarily disable validation (for testing only - not recommended for production)

---

### Timezone Issues

**Symptom**: `TypeError: can't compare offset-naive and offset-aware datetimes`

**Cause**: Mixing naive and timezone-aware datetimes

**Solution**: All datetime comparisons now handle both types correctly

---

### CSS Overlapping Issues

**Symptom**: Seat map elements overlapping on small screens

**Cause**: Grid columns too wide for mobile screens

**Solution**: CSS now includes responsive media query:
```css
@media (max-width: 600px) {
  .seat-map {
    grid-template-columns: repeat(auto-fill, minmax(35px, 1fr));
    gap: 4px;
  }
}
```

---

### Frontend Not Loading

**Symptom**: Frontend shows old version after changes

**Cause**: Browser caching

**Solutions**:
1. Hard refresh: Ctrl + Shift + R (Windows) or Cmd + Shift + R (Mac)
2. Clear browser cache
3. Server is running with `--reload` flag, should auto-reload

---

### API 404 Errors

**Symptom**: `404 Not Found` for API endpoints

**Cause**: Routes not registered in main.py

**Solution**: Check `backend/main/main.py` to ensure router is included:
```python
from backend.routes.your_route import router as your_route_router
app.include_router(your_route_router)
```

---

## 📝 Environment Variables

The application uses the following configuration (can be modified in `backend/utility/database.py`):

```python
DATABASE_URL = "sqlite:///ticketmaster.db"  # SQLite database path
REDIS_HOST = "localhost"                   # Redis server host
REDIS_PORT = 6379                          # Redis server port
REDIS_DB = 0                               # Redis database number
```

To use PostgreSQL instead of SQLite:
```python
DATABASE_URL = "postgresql://user:password@localhost/dbname"
```

To use remote Redis:
```python
REDIS_HOST = "your-redis-host.com"
REDIS_PORT = 6379
```

---

## 🚀 Deployment Guide

### Production Deployment

1. **Use PostgreSQL instead of SQLite**:
```python
DATABASE_URL = "postgresql://user:password@localhost/ticketmaster"
```

2. **Use secure session cookies**:
```python
response.set_cookie(
    key="session_token",
    value=token,
    httponly=True,
    secure=True,  # HTTPS only
    samesite="strict"
)
```

3. **Enable CORS with specific origins**:
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

4. **Use production WSGI server**:
```bash
gunicorn backend.main.main:app --workers 4 --bind 0.0.0.0:8000
```

5. **Enable HTTPS**:
- Use reverse proxy (nginx) with SSL
- Configure SSL certificates

6. **Monitor Redis**:
- Set up Redis monitoring
- Configure Redis persistence
- Use Redis Sentinel for high availability

---

## 📄 License

This project is open source and available under the MIT License.

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes
4. Run tests: `python -m pytest tests/`
5. Ensure all tests pass
6. Commit your changes: `git commit -m 'Add amazing feature'`
7. Push to branch: `git push origin feature/amazing-feature`
8. Open a Pull Request

---

## 📞 Support

For issues or questions, please open an issue on GitHub: https://github.com/yoasios/Ticketmaster/issues

---

**Built with ❤️ using FastAPI and vanilla JavaScript**
