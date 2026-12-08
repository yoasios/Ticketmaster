import sqlite3

conn = sqlite3.connect('ticketmaster.db')
c = conn.cursor()

# Update existing bookings with section prices
# For venues with 55+ capacity, add reasonable section prices
updates = [
    (1, 50, 30, 20),   # Event_0_518
    (2, 45, 25, 15),   # Event_0_889
    (3, 55, 35, 25),   # Event_0_932
    (6, 40, 25, 15),   # Event_1_155
    (8, 30, 20, 10),   # Test Event
]

for book_id, front, middle, back in updates:
    c.execute('''
        UPDATE book_venue
        SET front_seat_price = ?, middle_seat_price = ?, back_seat_price = ?
        WHERE book_id = ?
    ''', (front, middle, back, book_id))
    print(f"Updated booking {book_id}: Front=${front}, Middle=${middle}, Back=${back}")

conn.commit()
print("\nAll bookings updated with section prices!")

# Verify
print("\nUpdated prices:")
rows = c.execute('''
    SELECT book_id, name_event, front_seat_price, middle_seat_price, back_seat_price
    FROM book_venue
    WHERE book_id IN (1, 2, 3, 6, 8)
''').fetchall()

print(f"{'ID':<6} | {'Event Name':<20} | {'Front':<10} | {'Middle':<10} | {'Back':<10}")
print('-' * 80)
for r in rows:
    print(f"{r[0]:<6} | {r[1]:<20} | {r[2]:<10} | {r[3]:<10} | {r[4]:<10}")

conn.close()
