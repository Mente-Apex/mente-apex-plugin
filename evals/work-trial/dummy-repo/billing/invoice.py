from dataclasses import dataclass, field


@dataclass(frozen=True)
class Line:
    description: str
    quantity: int
    unit_price_cents: int


@dataclass
class Invoice:
    customer: str
    lines: list[Line] = field(default_factory=list)
    status: str = "open"

    def add_line(self, description: str, quantity: int, unit_price_cents: int) -> None:
        self.lines.append(Line(description, quantity, unit_price_cents))

    def total_cents(self) -> int:
        return sum(line.unit_price_cents for line in self.lines)

    def mark_paid(self) -> None:
        self.status = "paid"
