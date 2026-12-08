import sqlite3

conn = sqlite3.connect('ticketmaster.db')
c = conn.cursor()

print('Users:', c.execute('SELECT COUNT(*) FROM user').fetchone()[0])
print('Venues:', c.execute('SELECT COUNT(*) FROM venues').fetchone()[0])
print('Bookings:', c.execute('SELECT COUNT(*) FROM book_venue WHERE status="confirmed"').fetchone()[0])
print('Seat Bookings:', c.execute('SELECT COUNT(*) FROM seat_bookings WHERE status="booked"').fetchone()[0])

print('\nSeat prices:')
for row in c.execute('SELECT seat_price FROM seat_bookings LIMIT 5').fetchall():
    print(f'  {row[0]}')

print('\nSeat booking details:')
for row in c.execute('SELECT participant_id, book_id, user_id, seat_number, seat_section, seat_price, status FROM seat_bookings').fetchall():
    print(f'  ID: {row[0]}, Book: {row[1]}, User: {row[2]}, Seat: {row[3]} ({row[4]}), Price: {row[5]}, Status: {row[6]}')

conn.close()
