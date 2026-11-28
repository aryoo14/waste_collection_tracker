from collections import namedtuple, defaultdict
from datetime import date, datetime, timedelta
import json
from pathlib import Path

COLLECTION_POINTS = [
    "Main Canteen",
    "Library",
    "Hostel Block A",
    "Admin Block",
    "Computer Applications Dept",
]

CATEGORIES = ["Paper", "Food", "Plastic", "Glass", "E-waste"]

MAX_WEIGHT_KG = 1000  
DATA_FILE = Path(__file__).with_name("waste_records.json")

# One pickup record. Its fields are read like record.weight (namedtuple)
Pickup = namedtuple("Pickup", ["id", "date", "point", "category", "weight"])



# Core logic

def add_record(records, day, point, category, weight):
    """Create a Pickup, add it to the records list and return it."""
    next_id = max((record.id for record in records), default=0) + 1
    record = Pickup(next_id, day, point, category, weight)
    records.append(record)  # changes the caller's list (pass by reference)
    return record


def filter_records(records, point="All", category="All"):
    """Return the records that match the point and category ("All" = any)."""
    matches = []
    for record in records:
        point_ok = (point == "All") or (record.point == point)
        category_ok = (category == "All") or (record.category == category)
        if point_ok and category_ok:
            matches.append(record)
    return matches


def get_week_range(day):
    """Return the Monday and the Sunday of the week that contains `day`."""
    start = day - timedelta(days=day.weekday())  # weekday(): Monday is 0
    end = start + timedelta(days=6)
    return start, end  # two values are returned as a tuple


def weekly_totals(records, start, end):
    """Return a dictionary of the total kg per category from start to end."""
    totals = defaultdict(float)  # a category with no pickups gives 0.0
    for record in records:
        if start <= record.date <= end:
            totals[record.category] += record.weight
    return totals



# Sample data

def load_sample_data():
    """Return a list of pickup records covering three weeks."""
    sample = [
        # (date, collection point, category, weight in kg)
        # Week of 2 Nov 2026
        (date(2026, 11, 2), "Main Canteen", "Food", 41.5),
        (date(2026, 11, 2), "Hostel Block A", "Food", 33.0),
        (date(2026, 11, 3), "Library", "Paper", 12.8),
        (date(2026, 11, 4), "Admin Block", "Paper", 9.4),
        (date(2026, 11, 4), "Main Canteen", "Plastic", 7.2),
        (date(2026, 11, 5), "Computer Applications Dept", "E-waste", 3.1),
        (date(2026, 11, 6), "Hostel Block A", "Plastic", 5.6),
        (date(2026, 11, 7), "Main Canteen", "Glass", 4.5),
        # Week of 9 Nov 2026
        (date(2026, 11, 9), "Main Canteen", "Food", 44.0),
        (date(2026, 11, 9), "Hostel Block A", "Food", 36.5),
        (date(2026, 11, 10), "Library", "Paper", 14.2),
        (date(2026, 11, 10), "Admin Block", "Paper", 10.1),
        (date(2026, 11, 11), "Main Canteen", "Plastic", 8.0),
        (date(2026, 11, 12), "Hostel Block A", "Glass", 6.3),
        (date(2026, 11, 13), "Computer Applications Dept", "Paper", 7.5),
        (date(2026, 11, 14), "Library", "Plastic", 4.9),
        # Week of 16 Nov 2026
        (date(2026, 11, 16), "Main Canteen", "Food", 39.0),
        (date(2026, 11, 16), "Hostel Block A", "Food", 31.5),
        (date(2026, 11, 17), "Library", "Paper", 13.6),
        (date(2026, 11, 18), "Admin Block", "Paper", 8.8),
        (date(2026, 11, 18), "Main Canteen", "Plastic", 6.7),
        (date(2026, 11, 19), "Computer Applications Dept", "E-waste", 2.4),
        (date(2026, 11, 20), "Hostel Block A", "Glass", 5.2),
    ]
    records = []
    for day, point, category, weight in sample:  # unpack each tuple
        add_record(records, day, point, category, weight)
    return records


def load_records():
    """Load saved pickups, or create the initial saved sample records."""
    if not DATA_FILE.exists():
        records = load_sample_data()
        save_records(records)
        return records

    with DATA_FILE.open("r", encoding="utf-8") as data_file:
        saved_records = json.load(data_file)
    return [
        Pickup(
            item["id"],
            date.fromisoformat(item["date"]),
            item["point"],
            item["category"],
            item["weight"],
        )
        for item in saved_records
    ]


def save_records(records):
    """Save all pickups so they are available the next time the program runs."""
    saved_records = [
        {
            "id": record.id,
            "date": record.date.isoformat(),
            "point": record.point,
            "category": record.category,
            "weight": record.weight,
        }
        for record in records
    ]
    with DATA_FILE.open("w", encoding="utf-8") as data_file:
        json.dump(saved_records, data_file, indent=2)



# Input helpers: keep asking until the answer is valid


def choose_option(title, options):
    """Show a numbered list and return the option the user picks."""
    print(title)
    for number in range(1, len(options) + 1):
        print(f"  {number}. {options[number - 1]}")
    valid_numbers = [str(n) for n in range(1, len(options) + 1)]
    while True:
        answer = input("Enter number: ").strip()
        if answer in valid_numbers:
            return options[int(answer) - 1]
        print("  Please enter a number from the list.")


def read_weight():
    """Ask for the weight in kg until a valid number is typed."""
    while True:
        text = input("Weight in kg: ").strip()
        try:
            weight = float(text)
            if 0 < weight <= MAX_WEIGHT_KG:
                return weight
            print(f"  Weight must be above 0 and at most {MAX_WEIGHT_KG} kg.")
        except ValueError:
            print("  Please enter a number, for example 12.5")


def read_date(prompt, default):
    """Ask for a date as YYYY-MM-DD. Pressing Enter gives the default."""
    while True:
        text = input(prompt).strip()
        if text == "":
            return default
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            print("  Please use the format YYYY-MM-DD, e.g. 2026-11-18")


# ---------------------------------------------------------------------
# Display functions
# ---------------------------------------------------------------------

def print_records(rows):
    """Print the pickup records as a table with a total at the bottom."""
    if len(rows) == 0:
        print("No matching records.")
        return
    header = (f"{'ID':<4} {'Date':<11} {'Collection point':<28} "
              f"{'Category':<9} {'Weight (kg)':>11}")
    print()
    print(header)
    print("-" * len(header))
    total = 0
    for record in rows:
        date_text = str(record.date)
        print(f"{record.id:<4} {date_text:<11} {record.point:<28} "
              f"{record.category:<9} {record.weight:>11.2f}")
        total += record.weight
    print("-" * len(header))
    print(f"{len(rows)} record(s), total weight {total:.2f} kg")


def print_pickup_notification(records, record):
    """Show the collected waste and the total for this point and date."""
    point_records = [
        item for item in records
        if item.point == record.point and item.date == record.date
    ]
    totals = defaultdict(float)
    for item in point_records:
        totals[item.category] += item.weight

    print("\n--- Pickup collected successfully ---")
    print(f"Collection point: {record.point}")
    print(f"Date: {record.date}")
    print("Waste collected at this pickup:")
    for category in CATEGORIES:
        if totals[category]:
            print(f"  {category}: {totals[category]:.2f} kg")
    print(f"Total collected: {sum(totals.values()):.2f} kg")


def print_weekly_summary(totals, start, end):
    """Print the weekly totals table for the week from start to end."""
    grand_total = 0
    for category in CATEGORIES:
        grand_total += totals[category]
    print(f"\nWeek {start} to {end} (Monday to Sunday)")
    if grand_total == 0:
        print("No pickups were recorded in this week.")
        return
    print(f"{'Category':<10} {'Total (kg)':>10} {'Share':>7}")
    print("-" * 29)
    heaviest = CATEGORIES[0]
    for category in CATEGORIES:
        kg = totals[category]
        share = kg / grand_total * 100
        print(f"{category:<10} {kg:>10.2f} {share:>6.1f}%")
        if kg > totals[heaviest]:
            heaviest = category
    print("-" * 29)
    print(f"{'All waste':<10} {grand_total:>10.2f}")
    print(f"Heaviest category: {heaviest} ({totals[heaviest]:.2f} kg)")


# ---------------------------------------------------------------------
# The three core operations (menu actions)
# ---------------------------------------------------------------------

def record_pickup(records):
    """Core operation 1: record a new pickup."""
    print("\n--- Record a pickup ---")
    point = choose_option("Collection point:", COLLECTION_POINTS)
    category = choose_option("Waste category:", CATEGORIES)
    weight = read_weight()
    day = read_date("Pickup date YYYY-MM-DD (Enter for today): ",
                    date.today())
    record = add_record(records, day, point, category, weight)
    save_records(records)
    print(f"Saved record #{record.id}.")
    print_pickup_notification(records, record)


def view_records(records):
    """Core operation 2: view the records, optionally filtered."""
    print("\n--- View pickup records ---")
    point = choose_option("Filter by collection point:",
                          ["All"] + COLLECTION_POINTS)
    category = choose_option("Filter by category:", ["All"] + CATEGORIES)
    rows = filter_records(records, point=point, category=category)
    print_records(rows)


def weekly_summary(records):
    """Core operation 3: total weight per category for one week."""
    print("\n--- Weekly summary by category ---")
    if len(records) == 0:
        print("No records yet.")
        return
    latest = max([record.date for record in records])
    day = read_date("Any date in the week YYYY-MM-DD "
                    "(Enter for the latest week): ", latest)
    start, end = get_week_range(day)
    totals = weekly_totals(records, start, end)
    print_weekly_summary(totals, start, end)


def delete_pickup(records):
    """Delete a pickup by ID and save the updated records."""
    print("\n--- Delete a pickup ---")
    if not records:
        print("No records to delete.")
        return

    print_records(records)
    while True:
        answer = input("Enter the ID to delete (0 to cancel): ").strip()
        try:
            record_id = int(answer)
        except ValueError:
            print("  Please enter a valid record ID.")
            continue

        if record_id == 0:
            print("Deletion cancelled.")
            return

        record = next((item for item in records if item.id == record_id), None)
        if record is None:
            print(f"No record found with ID {record_id}.")
            continue

        confirm = input(
            f"Delete record #{record.id} ({record.category}, "
            f"{record.weight:.2f} kg from {record.point})? (y/n): "
        ).strip().lower()
        if confirm == "y":
            records.remove(record)
            save_records(records)
            print(f"Deleted record #{record.id}.")
        else:
            print("Deletion cancelled.")
        return



# Main menu loop


def show_menu():
    print("\n===== Waste Collection Tracker =====")
    print("1. Record a pickup")
    print("2. View pickup records")
    print("3. Weekly summary by category")
    print("4. Delete a pickup")
    print("0. Exit")


def main():
    records = load_records()
    print(f"Loaded {len(records)} pickup records.")
    while True:
        show_menu()
        choice = input("Choose an option: ").strip()
        if choice == "1":
            record_pickup(records)
        elif choice == "2":
            view_records(records)
        elif choice == "3":
            weekly_summary(records)
        elif choice == "4":
            delete_pickup(records)
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("Invalid option. Please enter 0, 1, 2, 3 or 4.")


# Start the program
main()
