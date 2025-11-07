import mysql.connector
from datetime import date
from tabulate import tabulate  

# Function to display available buses for the selected route and date
def display_available_buses(origin, destination, cursor):
    query = """
    SELECT bus_id, bus_name, departure_time, arrival_time, total_seats, available_seats, available_seat_numbers, fare_per_seat 
    FROM Buses 
    WHERE origin = %s AND destination = %s AND available_seats > 0;
    """
    cursor.execute(query, (origin, destination))
    buses = cursor.fetchall()

    if not buses:
        print("No buses available for the selected route and date.")
        return None
    
    # Create a list of headers and data for tabulation
    headers = ["Bus ID", "Bus Name", "Departure", "Arrival", "Total Seats", "Available Seats", "Fare per Seat (₹)", "Available Seat Numbers"]
    table_data = [
        [bus[0], bus[1], bus[2], bus[3], bus[4], bus[5], bus[7], bus[6]] for bus in buses]
    
    
    # Print table in a neat format
    print("\nAvailable Buses:")
    print(tabulate(table_data, headers, tablefmt="grid"))

    return buses

# Function to get bus information based on bus_id
def get_bus_info(bus_id, cursor):
    cursor.execute("SELECT bus_name, origin, destination, available_seat_numbers FROM Buses WHERE bus_id = %s", (bus_id,))
    return cursor.fetchone()

# Function to book tickets with seat selection and passenger names
def book_ticket(bus_id, seats_requested, passenger_names, chosen_seats, travel_date, cursor, connection):
    # Fetch available seats and fare per seat for the selected bus
    cursor.execute("SELECT available_seats, available_seat_numbers, fare_per_seat FROM Buses WHERE bus_id = %s", (bus_id,))
    bus_info = cursor.fetchone()
    available_seats, available_seat_numbers, fare_per_seat = bus_info

    available_seat_list = available_seat_numbers.split(',')
    chosen_seat_list = chosen_seats.split(',')

    if available_seats < seats_requested:
        print(f"Only {available_seats} seats are available.")
        return False, None
    
    # Check if chosen seats are available
    if not set(chosen_seat_list).issubset(set(available_seat_list)):
        print(f"Some of the chosen seats {chosen_seat_list} are not available.")
        return False, None

    # Calculate total fare
    total_fare = seats_requested * fare_per_seat

    # Update available seat numbers by removing the chosen seats
    updated_seat_numbers = ','.join([seat for seat in available_seat_list if seat not in chosen_seat_list])

    # Update available seats and seat numbers in the Buses table
    cursor.execute("UPDATE Buses SET available_seats = available_seats - %s, available_seat_numbers = %s WHERE bus_id = %s", 
                   (seats_requested, updated_seat_numbers, bus_id))

    # Insert booking into the Bookings table for each passenger
    for i in range(seats_requested):
        cursor.execute("""
        INSERT INTO Bookings (bus_id, passenger_name, seat_count, seat_numbers, total_fare, payment_method, booking_date) 
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (bus_id, passenger_names[i], 1, chosen_seat_list[i], fare_per_seat, 'Pending', date.today()))

    connection.commit()


    # Return booking details for later confirmation
    return True, {
        "passenger_names": passenger_names,
        "bus_name": get_bus_info(bus_id, cursor)[0],  # Fetch bus name
        "origin": get_bus_info(bus_id, cursor)[1],  # Fetch origin
        "destination": get_bus_info(bus_id, cursor)[2],  # Fetch destination
        "travel_date": travel_date,
        "seat_numbers": chosen_seats,
        "total_fare": total_fare
    }

# Function for payment
def payment(total_fare):
    print("\nTotal Fare: ₹", total_fare)
    print("Choose payment method:")
    print("1. Credit Card")
    print("2. Debit Card")
    print("3. Net Banking")
    print("4. UPI")
    
    payment_choice = int(input("Enter payment choice: "))
    payment_methods = {1: "Credit Card", 2: "Debit Card", 3: "Net Banking", 4: "UPI"}
    payment_method = payment_methods.get(payment_choice, "Unknown")

    print("Payment successful via", payment_method)
    return payment_method


# Function to display booking confirmation after payment
def display_confirmation(booking_details, payment_method):
    print(f"\nTicket booked successfully for {', '.join(booking_details['passenger_names'])}.")
    print(f"Bus: {booking_details['bus_name']}")
    print(f"Origin: {booking_details['origin']}")
    print(f"Destination: {booking_details['destination']}")
    print(f"Date of Travel: {booking_details['travel_date']}")
    print(f"Seat Numbers: {booking_details['seat_numbers']}")
    print(f"Total Fare: ₹{booking_details['total_fare']}")
    print(f"Payment Method: {payment_method}")

# Main function to drive the booking system
def main():
    # Connect to MySQL database
    connection = mysql.connector.connect(
        host="localhost",
        user="root",
        password="adithyasrinivasan",  
        database="bus"
    )
    cursor = connection.cursor()

    while True:
        # Input details
        origin = input("Enter Origin: ")
        destination = input("Enter Destination: ")
        travel_date = input("Enter Date of Travel (YYYY-MM-DD): ")

        # Display available buses
        buses = display_available_buses(origin, destination, cursor)
        if not buses:
            connection.close()
            return

        # Choose bus and number of seats
        bus_id = int(input("Enter the Bus ID of the bus you want to book: "))
        seats_requested = int(input("Enter number of seats to book: "))

        # Collect passenger names
        passenger_names = []
        for i in range(seats_requested):
            passenger_name = input(f"Enter passenger name for seat {i + 1}: ")
            passenger_names.append(passenger_name)

        # Show available seat numbers and ask for selection
        bus_info = get_bus_info(bus_id, cursor)
        available_seat_numbers = bus_info[3]
        print(f"Available seat numbers: {available_seat_numbers}")
        chosen_seats = input(f"Enter {seats_requested} seat numbers from available seat numbers (comma-separated): ")

        # Book the ticket and get booking details
        booking_successful, booking_details = book_ticket(bus_id, seats_requested, passenger_names, chosen_seats, travel_date, cursor, connection)
        if not booking_successful:
            print("Booking failed. Please try again.")
            continue

        # Proceed to payment
        payment_method = payment(booking_details['total_fare'])

        # After successful payment, update booking and show confirmation
        # Update the payment method for each passenger individually
        for passenger_name in passenger_names:
            cursor.execute("""
            UPDATE Bookings 
            SET payment_method = %s 
            WHERE bus_id = %s AND passenger_name = %s AND booking_date=%s
            """, (payment_method, bus_id, passenger_name, date.today()))

        connection.commit()

        # Display booking confirmation
        display_confirmation(booking_details, payment_method)

        # Ask if the user wants to book another ticket
        another_booking = input("Do you want to book another ticket? (yes/no): ")
        if another_booking.lower() != 'yes':
            break

    connection.close()

if __name__ == "__main__":
    main()
