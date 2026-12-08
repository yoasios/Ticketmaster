import sqlite3

conn = sqlite3.connect('ticketmaster.db')
c = conn.cursor()

print('Booking Section Prices:')
print('=' * 80)
rows = c.execute('''
    SELECT book_id, name_event, front_seat_price, middle_seat_price, back_seat_price
    FROM book_venue
    WHERE status="confirmed"
    LIMIT 10
''').fetchall()

print(f"{'ID':<6} | {'Event Name':<20} | {'Front':<10} | {'Middle':<10} | {'Back':<10}")
print('-' * 80)
for r in rows:
    print(f"{r[0]:<6} | {r[1]:<20} | {r[2] or 'NULL':<10} | {r[3] or 'NULL':<10} | {r[4] or 'NULL':<10}")

conn.close()
