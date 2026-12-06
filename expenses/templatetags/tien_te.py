from django import template

register = template.Library()


@register.filter
def tien_viet(value):
    if value is None:
        return ""
    return f"{value:,}".replace(",", ".")