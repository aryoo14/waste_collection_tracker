from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
import json
import math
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


@dataclass(frozen=True)
class Pickup:
    """A single waste collection record."""

    id: int
    date: date
    point: str
    category: str
    weight: float

    def __post_init__(self):
        if isinstance(self.id, bool) or not isinstance(self.id, int) or self.id <= 0:
            raise ValueError("Pickup ID must be a positive integer.")
        if not isinstance(self.date, date):
            raise ValueError("Pickup date must be a date.")
        if self.point not in COLLECTION_POINTS:
            raise ValueError(f"Unknown collection point: {self.point}")
        if self.category not in CATEGORIES:
            raise ValueError(f"Unknown waste category: {self.category}")
        if isinstance(self.weight, bool) or not isinstance(self.weight, (int, float)):
            raise ValueError("Weight must be a number.")
        if not math.isfinite(self.weight) or not 0 < self.weight <= MAX_WEIGHT_KG:
            raise ValueError(
                f"Weight must be above 0 and at most {MAX_WEIGHT_KG} kg."
            )
        object.__setattr__(self, "weight", float(self.weight))


class PickupRepository:
    """Loads and saves pickups in the existing JSON file format."""

    def __init__(self, path=DATA_FILE):
        self.path = Path(path)

    def load(self):
        if not self.path.exists():
            records = load_sample_data()
            self.save(records)
            return records

        with self.path.open("r", encoding="utf-8") as data_file:
            saved_records = json.load(data_file)
        if not isinstance(saved_records, list):
            raise ValueError("The pickup data file must contain a JSON list.")

        records = []
        for position, item in enumerate(saved_records, 1):
            try:
                records.append(
                    Pickup(
                        id=item["id"],
                        date=date.fromisoformat(item["date"]),
                        point=item["point"],
                        category=item["category"],
                        weight=item["weight"],
                    )
                )
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError(
                    f"Record number {position} in the data file is not valid ({error})."
                )
        return records

    def save(self, records):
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
        with self.path.open("w", encoding="utf-8") as data_file:
            json.dump(saved_records, data_file, indent=2)


class WasteCollectionService:
    """Provides pickup operations independently of the console interface."""

    def __init__(self, repository, records):
        self.repository = repository
        self._records = list(records)
        ids = [record.id for record in self._records]
        if len(ids) != len(set(ids)):
            raise ValueError("The pickup data has two records with the same ID.")
        self._next_id = max(ids, default=0) + 1

    @property
    def records(self):
        return tuple(self._records)

    def get_pickup(self, record_id):
        return next(
            (record for record in self._records if record.id == record_id),
            None,
        )

    def latest_date(self):
        """Return the date of the most recent pickup, or None if there are none."""
        if not self._records:
            return None
        return max(record.date for record in self._records)

    def add_pickup(self, day, point, category, weight):
        record = Pickup(self._next_id, day, point, category, weight)
        updated_records = self._records + [record]
        self.repository.save(updated_records)
        self._records = updated_records
        self._next_id += 1
        return record

    def get_pickups(
        self,
        point=None,
        category=None,
        start_date=None,
        end_date=None,
    ):
        if point is not None and point not in COLLECTION_POINTS:
            raise ValueError(f"Unknown collection point: {point}")
        if category is not None and category not in CATEGORIES:
            raise ValueError(f"Unknown waste category: {category}")
        if start_date is not None and not isinstance(start_date, date):
            raise ValueError("Start date must be a date.")
        if end_date is not None and not isinstance(end_date, date):
            raise ValueError("End date must be a date.")
        if start_date is not None and end_date is not None and start_date > end_date:
            raise ValueError("Start date cannot be after end date.")

        return [
            record
            for record in self._records
            if (point is None or record.point == point)
            and (category is None or record.category == category)
            and (start_date is None or record.date >= start_date)
            and (end_date is None or record.date <= end_date)
        ]

    def update_pickup(
        self,
        record_id,
        *,
        day=None,
        point=None,
        category=None,
        weight=None,
    ):
        existing = self.get_pickup(record_id)
        if existing is None:
            raise LookupError(f"No pickup found with ID {record_id}.")

        updated = replace(
            existing,
            date=existing.date if day is None else day,
            point=existing.point if point is None else point,
            category=existing.category if category is None else category,
            weight=existing.weight if weight is None else weight,
        )
        updated_records = [
            updated if record.id == record_id else record
            for record in self._records
        ]
        self.repository.save(updated_records)
        self._records = updated_records
        return updated

    def delete_pickup(self, record_id):
        existing = self.get_pickup(record_id)
        if existing is None:
            raise LookupError(f"No pickup found with ID {record_id}.")

        updated_records = [
            record for record in self._records if record.id != record_id
        ]
        self.repository.save(updated_records)
        self._records = updated_records
        return existing

    def daily_totals(self, point, day):
        """Return {category: kg} collected at one point on one day."""
        totals = defaultdict(float)
        for record in self.get_pickups(point=point, start_date=day, end_date=day):
            totals[record.category] += record.weight
        return totals

    def weekly_totals(self, start, end):
        if start > end:
            raise ValueError("Start date cannot be after end date.")

        totals = {category: 0.0 for category in CATEGORIES}
        for record in self._records:
            if start <= record.date <= end:
                totals[record.category] += record.weight
        return totals

    def weekly_summary(self, day):
        """Return (start, end, totals) for the Monday-to-Sunday week of day."""
        try:
            start, end = get_week_range(day)
        except OverflowError:
            raise ValueError("That date is too close to the calendar limit.")
        return start, end, self.weekly_totals(start, end)


def get_week_range(day):
    """Return the Monday and Sunday of the week containing day."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def load_sample_data():
    """Create the initial sample pickups when no JSON file exists."""
    sample = [
        (date(2026, 11, 2), "Main Canteen", "Food", 41.5),
        (date(2026, 11, 2), "Hostel Block A", "Food", 33.0),
        (date(2026, 11, 3), "Library", "Paper", 12.8),
        (date(2026, 11, 4), "Admin Block", "Paper", 9.4),
        (date(2026, 11, 4), "Main Canteen", "Plastic", 7.2),
        (date(2026, 11, 5), "Computer Applications Dept", "E-waste", 3.1),
        (date(2026, 11, 6), "Hostel Block A", "Plastic", 5.6),
        (date(2026, 11, 7), "Main Canteen", "Glass", 4.5),
        (date(2026, 11, 9), "Main Canteen", "Food", 44.0),
        (date(2026, 11, 9), "Hostel Block A", "Food", 36.5),
        (date(2026, 11, 10), "Library", "Paper", 14.2),
        (date(2026, 11, 10), "Admin Block", "Paper", 10.1),
        (date(2026, 11, 11), "Main Canteen", "Plastic", 8.0),
        (date(2026, 11, 12), "Hostel Block A", "Glass", 6.3),
        (date(2026, 11, 13), "Computer Applications Dept", "Paper", 7.5),
        (date(2026, 11, 14), "Library", "Plastic", 4.9),
        (date(2026, 11, 16), "Main Canteen", "Food", 39.0),
        (date(2026, 11, 16), "Hostel Block A", "Food", 31.5),
        (date(2026, 11, 17), "Library", "Paper", 13.6),
        (date(2026, 11, 18), "Admin Block", "Paper", 8.8),
        (date(2026, 11, 18), "Main Canteen", "Plastic", 6.7),
        (date(2026, 11, 19), "Computer Applications Dept", "E-waste", 2.4),
        (date(2026, 11, 20), "Hostel Block A", "Glass", 5.2),
    ]
    return [
        Pickup(record_id, day, point, category, weight)
        for record_id, (day, point, category, weight) in enumerate(sample, 1)
    ]


class ConsoleApp:
    """Handles terminal input and output for the waste collection tracker."""

    def __init__(self, service):
        self.service = service

    @staticmethod
    def is_number(text):
        """True for a short string of ordinary digits, safe to pass to int()."""
        return text.isdecimal() and len(text) <= 9

    @staticmethod
    def choose_option(title, options):
        print(title)
        for number, option in enumerate(options, 1):
            print(f"  {number}. {option}")
        while True:
            answer = input("Enter number: ").strip()
            if ConsoleApp.is_number(answer) and 1 <= int(answer) <= len(options):
                return options[int(answer) - 1]
            print("  Please enter a number from the list.")

    @staticmethod
    def read_weight(default=None):
        prompt = "Weight in kg"
        if default is not None:
            prompt += f" (Enter to keep {default:.2f})"
        prompt += ": "

        while True:
            text = input(prompt).strip()
            if text == "" and default is not None:
                return default
            try:
                weight = float(text)
                if math.isfinite(weight) and 0 < weight <= MAX_WEIGHT_KG:
                    return weight
                print(f"  Weight must be above 0 and at most {MAX_WEIGHT_KG} kg.")
            except ValueError:
                print("  Please enter a number, for example 12.5")

    @staticmethod
    def read_date(prompt, default=None):
        while True:
            text = input(prompt).strip()
            if text == "" and default is not None:
                return default
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                print("  Please use the format YYYY-MM-DD, e.g. 2026-11-18")

    def ask_for_record(self, action):
        """Ask for a record ID until a real record is chosen; None means cancelled."""
        while True:
            answer = input(f"Enter the ID to {action} (0 to cancel): ").strip()
            if not self.is_number(answer):
                print("  Please enter a valid record ID.")
                continue
            record_id = int(answer)
            if record_id == 0:
                return None
            record = self.service.get_pickup(record_id)
            if record is not None:
                return record
            print(f"No record found with ID {record_id}.")

    @staticmethod
    def print_records(rows):
        if not rows:
            print("No matching records.")
            return

        header = (
            f"{'ID':<4} {'Date':<11} {'Collection point':<28} "
            f"{'Category':<9} {'Weight (kg)':>11}"
        )
        print()
        print(header)
        print("-" * len(header))
        total = 0.0
        for record in rows:
            print(
                f"{record.id:<4} {record.date!s:<11} {record.point:<28} "
                f"{record.category:<9} {record.weight:>11.2f}"
            )
            total += record.weight
        print("-" * len(header))
        print(f"{len(rows)} record(s), total weight {total:.2f} kg")

    def print_pickup_notification(self, record):
        totals = self.service.daily_totals(record.point, record.date)

        print("\n--- Pickup collected successfully ---")
        print(f"Collection point: {record.point}")
        print(f"Date: {record.date}")
        print("Waste collected at this point on this date:")
        for category in CATEGORIES:
            if totals[category]:
                print(f"  {category}: {totals[category]:.2f} kg")
        print(f"Total collected: {sum(totals.values()):.2f} kg")

    @staticmethod
    def print_weekly_summary(totals, start, end):
        grand_total = sum(totals.values())
        print(f"\nWeek {start} to {end} (Monday to Sunday)")
        if grand_total == 0:
            print("No pickups were recorded in this week.")
            return

        print(f"{'Category':<10} {'Total (kg)':>10} {'Share':>7}")
        print("-" * 29)
        for category in CATEGORIES:
            kg = totals[category]
            share = kg / grand_total * 100
            print(f"{category:<10} {kg:>10.2f} {share:>6.1f}%")
        heaviest = max(CATEGORIES, key=lambda category: totals[category])
        print("-" * 29)
        print(f"{'All waste':<10} {grand_total:>10.2f}")
        print(f"Heaviest category: {heaviest} ({totals[heaviest]:.2f} kg)")

    def record_pickup(self):
        print("\n--- Record a pickup ---")
        point = self.choose_option("Collection point:", COLLECTION_POINTS)
        category = self.choose_option("Waste category:", CATEGORIES)
        weight = self.read_weight()
        day = self.read_date(
            "Pickup date YYYY-MM-DD (Enter for today): ",
            date.today(),
        )
        record = self.service.add_pickup(day, point, category, weight)
        print(f"Saved record #{record.id}.")
        self.print_pickup_notification(record)

    def view_records(self):
        print("\n--- View pickup records ---")
        point = self.choose_option(
            "Filter by collection point:",
            ["All"] + COLLECTION_POINTS,
        )
        category = self.choose_option(
            "Filter by category:",
            ["All"] + CATEGORIES,
        )
        date_filter = self.choose_option(
            "Date filter:",
            ["Date range", "All data"],
        )
        start_date = None
        end_date = None
        if date_filter == "Date range":
            start_date = self.read_date("From date YYYY-MM-DD: ")
            end_date = self.read_date("To date YYYY-MM-DD: ")
            if start_date > end_date:
                print("Start date cannot be after end date.")
                return

        rows = self.service.get_pickups(
            point=None if point == "All" else point,
            category=None if category == "All" else category,
            start_date=start_date,
            end_date=end_date,
        )
        self.print_records(rows)

    def weekly_summary(self):
        print("\n--- Weekly summary by category ---")
        latest = self.service.latest_date()
        if latest is None:
            print("No records yet.")
            return

        day = self.read_date(
            "Any date in the week YYYY-MM-DD "
            "(Enter for the latest week): ",
            latest,
        )
        try:
            start, end, totals = self.service.weekly_summary(day)
        except ValueError as error:
            print(error)
            return
        self.print_weekly_summary(totals, start, end)

    def update_pickup(self):
        print("\n--- Update a pickup ---")
        if not self.service.records:
            print("No records to update.")
            return

        self.print_records(self.service.records)
        record = self.ask_for_record("update")
        if record is None:
            print("Update cancelled.")
            return

        point_choice = self.choose_option(
            f"Collection point (current: {record.point}):",
            ["Keep current"] + COLLECTION_POINTS,
        )
        category_choice = self.choose_option(
            f"Category (current: {record.category}):",
            ["Keep current"] + CATEGORIES,
        )
        weight = self.read_weight(default=record.weight)
        day = self.read_date(
            f"Date YYYY-MM-DD (Enter to keep {record.date}): ",
            record.date,
        )

        updated = self.service.update_pickup(
            record.id,
            day=day,
            point=None if point_choice == "Keep current" else point_choice,
            category=(
                None if category_choice == "Keep current" else category_choice
            ),
            weight=weight,
        )
        print(f"Updated record #{updated.id}.")

    def delete_pickup(self):
        print("\n--- Delete a pickup ---")
        if not self.service.records:
            print("No records to delete.")
            return

        self.print_records(self.service.records)
        record = self.ask_for_record("delete")
        if record is None:
            print("Deletion cancelled.")
            return

        confirm = input(
            f"Delete record #{record.id} ({record.category}, "
            f"{record.weight:.2f} kg from {record.point})? (y/n): "
        ).strip().lower()
        if confirm == "y":
            self.service.delete_pickup(record.id)
            print(f"Deleted record #{record.id}.")
        else:
            print("Deletion cancelled.")

    def run(self):
        print(f"Loaded {len(self.service.records)} pickup records.")
        while True:
            print("\n===== Waste Collection Tracker =====")
            print("1. Record a pickup")
            print("2. View pickup records")
            print("3. Weekly summary by category")
            print("4. Update a pickup")
            print("5. Delete a pickup")
            print("0. Exit")

            choice = input("Choose an option: ").strip()
            if choice == "1":
                self.record_pickup()
            elif choice == "2":
                self.view_records()
            elif choice == "3":
                self.weekly_summary()
            elif choice == "4":
                self.update_pickup()
            elif choice == "5":
                self.delete_pickup()
            elif choice == "0":
                print("Goodbye!")
                return
            else:
                print("Invalid option. Please enter 0, 1, 2, 3, 4 or 5.")


def main():
    try:
        repository = PickupRepository()
        service = WasteCollectionService(repository, repository.load())
    except (OSError, ValueError) as error:
        print(f"Could not load {DATA_FILE.name}: {error}")
        print("Fix or delete the file and run the program again.")
        return
    ConsoleApp(service).run()


if __name__ == "__main__":
    main()