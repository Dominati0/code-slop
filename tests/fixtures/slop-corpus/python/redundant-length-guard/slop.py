def notify(subscribers: list[str], message: str, send) -> int:
    sent = 0
    if len(subscribers) > 0:
        for address in subscribers:
            send(address, message)
            sent += 1
    return sent


def flag_overdue(invoices: list, today) -> None:
    if len(invoices) != 0:
        for invoice in invoices:
            if invoice.due < today:
                invoice.overdue = True
