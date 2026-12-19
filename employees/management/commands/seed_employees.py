from decimal import Decimal

from django.core.management.base import BaseCommand

from employees.models import Employee

SAMPLE = [
    ("Aarav Sharma", "aarav.sharma@example.com", "Engineering", "85000.00"),
    ("Priya Reddy", "priya.reddy@example.com", "Engineering", "92000.00"),
    ("Rohan Mehta", "rohan.mehta@example.com", "Sales", "60000.00"),
    ("Sneha Iyer", "sneha.iyer@example.com", "HR", "55000.00"),
    ("Vikram Singh", "vikram.singh@example.com", "Finance", "70000.00"),
    ("Ananya Das", "ananya.das@example.com", "Engineering", "78000.00"),
    ("Karthik Rao", "karthik.rao@example.com", "Sales", "58000.00"),
    ("Meera Nair", "meera.nair@example.com", "HR", "52000.00"),
    ("Arjun Patel", "arjun.patel@example.com", "Finance", "73000.00"),
    ("Divya Menon", "divya.menon@example.com", "Marketing", "64000.00"),
    ("John Mathew", "john.mathew@example.com", "Marketing", "61000.00"),
    ("Johnny Dsouza", "johnny.dsouza@example.com", "Engineering", "88000.00"),
]


class Command(BaseCommand):
    help = "Insert sample employees so you can test search, filters, sorting and pagination."

    def handle(self, *args, **options):
        created = 0
        for name, email, department, salary in SAMPLE:
            _, was_created = Employee.objects.get_or_create(
                email=email,
                defaults={"name": name, "department": department, "salary": Decimal(salary)},
            )
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"Seed complete: {created} new employee(s) added."))
