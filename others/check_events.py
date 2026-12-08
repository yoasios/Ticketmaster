import sqlite3

conn = sqlite3.connect('ticketmaster.db')
c = conn.cursor()

print('Confirmed Events with Venue Details:')
print('=' * 80)
rows = c.execute('''
    SELECT b.book_id, b.name_event, v.max_capacity, v.front_seats, v.middle_seats, v.back_seats, b.date
    FROM book_venue b
    JOIN venues v ON b.venue_id = v.venue_id
    WHERE b.status="confirmed"
    ORDER BY v.max_capacity DESC
    LIMIT 10
''').fetchall()

print(f"{'ID':<6} | {'Event Name':<20} | {'Capacity':<10} | {'Front':<6} | {'Middle':<6} | {'Back':<6} | {'Date'}")
print('-' * 80)
for r in rows:
    print(f"{r[0]:<6} | {r[1]:<20} | {r[2]:<10} | {r[3] or 0:<6} | {r[4] or 0:<6} | {r[5] or 0:<6} | {r[6]}")

conn.close()
