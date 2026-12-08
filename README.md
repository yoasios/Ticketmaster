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

## 🛠 Tech Stack

### Backend
- **Python 3.8+**
- **FastAPI** - Modern web framework
- **SQLAlchemy** - ORM for database operations
- **SQLite** - Database (can be switched to PostgreSQL/MySQL)
- **Redis** - Caching and distributed locking
- **Pydantic** - Data validation
- **Passlib/Bcrypt** - Password hashing

### Frontend
- **Vanilla HTML5**
- **CSS3** with CSS variables
- **Vanilla JavaScript (ES6+)**
- No frontend frameworks - pure DOM manipulation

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
│   │   └── view_your_venues.py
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
│   │   └── style.css            # Main stylesheet
│   ├── js/
│   │   ├── api.js               # API calls
│   │   ├── auth.js              # Authentication
│   │   ├── bookings.js          # Booking logic
│   │   ├── config.js            # Configuration
│   │   ├── events.js            # Events page logic
│   │   ├── main.js              # Page initialization
│   │   ├── seats.js             # Seat booking logic
│   │   ├── utils.js             # Utility functions
│   │   └── venues.js            # Venue logic
│   ├── book-seats.html          # Seat booking page
│   ├── event-seats.html         # View event seats
│   ├── explore-events.html      # Browse events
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
- `id` (Primary Key)
- `email` (Unique)
- `username` (Unique)
- `hash_password` (Bcrypt hashed)
- `created_at` (Timestamp)
- `account_age_days` (Account age in days)

### Venues (`venues` table)
- `venue_id` (Primary Key)
- `user_id` (Foreign Key to user)
- `name`
- `description`
- `location`
- `category`
- `price_per_hour`
- `max_capacity`
- `front_seats` (Front section capacity)
- `middle_seats` (Middle section capacity)
- `back_seats` (Back section capacity)
- `status` (active, inactive, booked)
- `created_at` (Timestamp)

### Bookings (`book_venue` table)
- `book_id` (Primary Key)
- `user_id` (Foreign Key to user)
- `venue_id` (Foreign Key to venues)
- `name_event`
- `description`
- `date` (Event date)
- `entry_time` (Event start time)
- `how_long` (Duration in hours)
- `how_many_people` (Attendee limit)
- `total_price`
- `status` (confirmed, cancelled, completed)
- `created_at` (Timestamp)
- `front_seat_price` (Optional: front section seat price)
- `middle_seat_price` (Optional: middle section seat price)
- `back_seat_price` (Optional: back section seat price)

### Seat Bookings (`seat_bookings` table)
- `participant_id` (Primary Key)
- `book_id` (Foreign Key to book_venue, CASCADE delete)
- `user_id` (Foreign Key to user)
- `venue_id` (Foreign Key to venues)
- `seat_number`
- `seat_section` (front, middle, back)
- `seat_price`
- `status` (booked, cancelled)
- `booked_at` (Timestamp)
- `cancelled_at` (Timestamp)
- `expires_at` (Event end time - auto expiration)

## 🔐 Business Rules

### Venue Booking Rules
1. **Account Age**: User must be 5+ days old to book a venue
2. **Redis Locking**: Venues are locked during booking to prevent double bookings
3. **Rebooking Limit**: Same venue cannot be rebooked within 6 days
4. **Date Validation**: Booking date must be in the future
5. **Price Validation**: Total price must be within reasonable limits based on venue price and duration
6. **Section Pricing**: Venues with 55+ capacity must specify seat breakdowns (front, middle, back)

### Seat Booking Rules
1. **Venue Capacity**: Only venues with 55+ capacity support seat booking
2. **Section Configuration**: Venue must have the requested seat section configured
3. **Seat Availability**: Seat number must be within section capacity
4. **Event Status**: Only confirmed events can have seat bookings
5. **Past Events**: Cannot book seats for events that have ended
6. **Redis Locking**: Seats are atomically locked to prevent double bookings
7. **Duplicate Prevention**: Database unique constraint + Redis locking
8. **Attendee Limit**: Cannot exceed booking's attendee limit
9. **Expiration**: Seat bookings expire at event end time

### Event Update Rules
1. **Ownership**: Only event host can update event details
2. **Status**: Only confirmed events can be updated
3. **Date/Time**: Cannot change event date/time once booked (prevents concurrency issues)
4. **Attendee Limit**: Cannot reduce below current seat bookings

### Seat Replacement Rules
1. **Atomic Operation**: Cancel old seat + book new seat in single transaction
2. **Ownership**: Only seat owner can replace their seat
3. **Status**: Only booked seats can be replaced
4. **Redis Locking**: Old seat unlocked only after new seat successfully locked
5. **Rollback**: If transaction fails, old seat is re-locked

## 🔌 API Endpoints

### Authentication
- `POST /signin` - Register new user
- `POST /login` - Login user
- `POST /logout` - Logout user
- `GET /protected` - Check authentication status

### Venues
- `GET /explore_venues` - Browse all venues
- `GET /search_venues` - Search venues by name/location/category
- `GET /venue/{venue_id}` - Get venue details
- `POST /add_venues` - Add new venue
- `GET /view_your_venues` - Get user's venues
- `PUT /update_your_venues/{venue_id}` - Update venue
- `GET /venue_bookings/{venue_id}` - Get bookings for a venue

### Bookings
- `POST /book_venue` - Book a venue for an event
- `GET /my_bookings` - Get user's bookings
- `PUT /cancel_booking/{booking_id}` - Cancel a booking
- `PUT /update_event/{booking_id}` - Update event details

### Events
- `GET /explore_events` - Browse all events (other users' events)
- `GET /explore_events/upcoming` - Get upcoming events
- `GET /explore_events/past` - Get past events

### Seat Bookings
- `POST /book_seat` - Book a seat for an event
- `GET /event_seats/{book_id}` - Get all seats for an event
- `GET /my_seat_bookings` - Get user's seat bookings
- `PUT /cancel_seat_booking/{participant_id}` - Cancel a seat booking
- `PUT /replace_seat/{participant_id}` - Replace a seat with another

### Utility
- `GET /health` - Health check endpoint
- `POST /refresh_db` - Refresh database (admin utility)

## 🎨 Frontend Pages

### Authentication
- **login.html** - User login
- **register.html** - User registration

### Venues
- **index.html** - Browse and search venues
- **venue.html** - View venue and book it
- **venue-detail.html** - View venue details and upcoming events
- **my-venues.html** - Manage user's venues

### Events
- **explore-events.html** - Browse events hosted by other users
- **my-bookings.html** - View user's bookings
- **update-event.html** - Update event details

### Seat Booking
- **book-seats.html** - Book seats with visual seat map
- **event-seats.html** - View booked seats for an event
- **my-seat-bookings.html** - View user's seat bookings

## 🧪 Testing

### Running Tests
```bash
# Run all tests
python -m pytest tests/

# Run specific test file
python -m pytest tests/business_logic_tests.py

# Run with verbose output
python -m pytest tests/ -v
```

### Test Scripts
```bash
# Create test user
python others/setup_test_user.py

# Recreate database
python others/recreate_database.py

# Simple integration test
python others/simple_com_test.py

# Stress test for seat booking
python others/stress_test_seats.py

# Debug seat booking
python others/test_seat_debug.py
```

### Test Coverage
- **Business Logic Tests**: 60+ tests covering booking, seat booking, validation
- **Concurrency Tests**: Redis locking, concurrent booking scenarios
- **Database Integrity**: Schema validation, constraint checks
- **Security Tests**: Input validation, authentication

## 🔒 Security Features

### Authentication
- Bcrypt password hashing
- Session-based authentication with HTTP-only cookies
- CSRF protection via same-site cookie policy

### Input Validation
- Pydantic schema validation
- SQL injection prevention via SQLAlchemy ORM
- XSS prevention via safe DOM manipulation (no innerHTML)

### Rate Limiting
- Redis-based rate limiting (when Redis is available)
- Fallback to database-based limiting

### Concurrency Protection
- Redis atomic locking for venues and seats
- Database unique constraints
- Transaction rollback on failure

## 🔄 Concurrency Handling

### Venue Booking
- Redis `SETNX` for atomic venue locking
- TTL automatically expires at event end
- Database rollback if Redis fails

### Seat Booking
- Redis `SETNX` for atomic seat locking
- Lock key: `seat:{book_id}:{section}:{number}`
- TTL automatically expires at event end
- Database unique constraint as backup

### Seat Replacement
- Atomic transaction: cancel old + book new
- Old seat unlocked only after new seat locked
- If transaction fails, old seat is re-locked

## 📝 Environment Variables

The application uses the following configuration (can be modified in `backend/utility/database.py`):

- `DATABASE_URL`: SQLite database path (default: `ticketmaster.db`)
- `REDIS_HOST`: Redis server host (default: `localhost`)
- `REDIS_PORT`: Redis server port (default: `6379`)

## 🐛 Troubleshooting

### Redis Connection Issues
If Redis is not available, the application will run in degraded mode:
- Caching disabled
- Venue locking disabled (relies on database constraints)
- Seat locking disabled (relies on database constraints)

### Database Issues
To recreate the database:
```bash
python others/recreate_database.py
```

### Account Age Issues
For testing, you can temporarily disable account age validation or set up a test user:
```bash
python others/setup_test_user.py
```

## 📄 License

This project is open source and available under the MIT License.

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests to ensure everything works
5. Submit a pull request

## 📞 Support

For issues or questions, please open an issue on GitHub.

---

**Built with ❤️ using FastAPI and vanilla JavaScript**
