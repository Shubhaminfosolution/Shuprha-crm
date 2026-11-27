from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter
def inr(value):
    """24000 -> 'Rs. 24,000/-'  |  100000 -> 'Rs. 1,00,000/-'"""
    try:
        value = Decimal(value).quantize(Decimal('0.01'))
    except (InvalidOperation, TypeError, ValueError):
        return value
    whole, frac = f"{abs(value):.2f}".split('.')
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ','.join(parts + [tail])
    number = whole if frac == '00' else f"{whole}.{frac}"
    sign = '-' if value < 0 else ''
    return f"Rs. {sign}{number}/-"