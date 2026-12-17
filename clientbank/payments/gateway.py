"""Учебная заглушка внешней платёжной системы.

Не отправляет запросы, не выполняет реальные платежи и не логирует реквизиты.
Внешние интеграции из архитектуры не подключены.
"""
from decimal import Decimal
from uuid import UUID


def send_transfer(
    operation_id: UUID, transfer_type: str, recipient: str,
    bank: str, amount: Decimal
) -> str:
    return "Успешно"


def send_payment(
    operation_id: UUID, recipient: str, bank: str, amount: Decimal
) -> str:
    return "Успешно"


def send_topup(operation_id: UUID, amount: Decimal) -> str:
    return "Успешно"
