"""Identify the parent section on a workspace detail page."""
from django import template

register = template.Library()


@register.filter
def section(path):
    root = path.strip("/").partition("/")[0]
    if path.startswith("/budget/full/"):
        return "desk"
    if root in {"period", "practice", "investigate", "check", "imports", "preview", "delete"}:
        return "spending"
    if root in {"access", "governance", "administration"}:
        return "team"
    return root
