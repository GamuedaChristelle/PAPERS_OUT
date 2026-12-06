
from abc import ABC, abstractmethod
from decimal import Decimal


PRINT_RATES = {
    "Letter": {
        False: Decimal("4.00"),
        True: Decimal("7.00")
    },
    "A4": {
        False: Decimal("4.00"),
        True: Decimal("7.00")
    },
    "Legal": {
        False: Decimal("5.00"),
        True: Decimal("8.00")
    }
}

EXPRESS_FEE = Decimal("10.00")


class PrintJob(ABC):

    def __init__(self, page_count, paper_size, is_color):
        if page_count <= 0:
            raise ValueError("Invalid page count.")

        if paper_size not in PRINT_RATES:
            raise ValueError("Invalid paper size.")

        self._page_count = page_count
        self._paper_size = paper_size
        self._is_color = is_color

    def get_rate(self):
        return PRINT_RATES[self._paper_size][self._is_color]

    def calculate_subtotal(self):
        return self._page_count * self.get_rate()

    @abstractmethod
    def calculate_cost(self):
        pass


class StandardPrintJob(PrintJob):

    def calculate_cost(self):
        return self.calculate_subtotal()


class RushPrintJob(PrintJob):

    def calculate_cost(self):
        return self.calculate_subtotal() + EXPRESS_FEE


if __name__ == "__main__":

    regular = StandardPrintJob(24, "A4", False)
    express = RushPrintJob(24, "A4", False)

    print("Regular printing: PHP", regular.calculate_cost())
    print("Express printing: PHP", express.calculate_cost())
