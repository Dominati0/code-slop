def notify(subscribers: list[str], message: str, send) -> int:
    for address in subscribers:
        send(address, message)
    return len(subscribers)


def flag_overdue(invoices: list, today) -> None:
    for invoice in invoices:
        if invoice.due < today:
            invoice.overdue = True
