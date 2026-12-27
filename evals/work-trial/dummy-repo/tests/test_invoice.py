from billing import Invoice


def test_a_new_invoice_is_open_and_empty():
    invoice = Invoice(customer="Acme")

    assert invoice.status == "open"
    assert invoice.total_cents() == 0


def test_the_total_of_single_unit_lines_is_their_sum():
    invoice = Invoice(customer="Acme")
    invoice.add_line("Consulting", 1, 12000)
    invoice.add_line("Hosting", 1, 3000)

    assert invoice.total_cents() == 15000


def test_marking_paid_changes_the_status():
    invoice = Invoice(customer="Acme")

    invoice.mark_paid()

    assert invoice.status == "paid"
