import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

@dataclass(frozen=True)
class Email:
    """An immutable value object representing a validated email address."""
    value: str

    def __post_init__(self):
        # Basic email validation regex
        regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(regex, self.value):
            raise ValueError(f"Invalid email address format: '{self.value}'")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class Money:
    """An immutable value object representing monetary amounts in a specific currency."""
    amount: Decimal
    currency: str = "USD"

    def __post_init__(self):
        # Round to 2 decimal places
        object.__setattr__(self, "amount", Decimal(self.amount).quantize(Decimal("0.01")))
        object.__setattr__(self, "currency", self.currency.upper())

        if len(self.currency) != 3:
            raise ValueError("Currency must be a 3-letter ISO code (e.g. USD, EUR)")

    def add(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(
                f"Cannot add different currencies: {self.currency} and {other.currency}"
            )
        return Money(self.amount + other.amount, self.currency)

    def subtract(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError(
                f"Cannot subtract different currencies: {self.currency} and {other.currency}"
            )
        return Money(self.amount - other.amount, self.currency)

    def multiply(self, factor: Decimal) -> "Money":
        return Money(self.amount * Decimal(factor), self.currency)

    def __str__(self) -> str:
        return f"{self.amount} {self.currency}"
