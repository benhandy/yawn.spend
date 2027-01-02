"""Group digits only in summary views. Never parse or round through float."""
from datetime import date

from django import template

register = template.Library()


@register.filter
def amount(value):
    """Keep cents on smaller amounts. Omit only redundant .00 on four or more digits."""
    whole, dot, fraction = value.partition(".")
    digits = whole.lstrip("+-")
    if not digits.isdigit():
        return value
    sign = whole[:len(whole) - len(digits)]
    return sign + format(int(digits), ",") + (dot + fraction if fraction != "00" or len(digits) < 4 else "")


@register.filter
def billing_date(day):
    return date.fromisoformat(day)


@register.filter
def usd_amount(value):
    """Show both cent digits where needed. Keep all sub-cent precision."""
    return amount(value + "0" if len(value.partition(".")[2]) == 1 else value)
