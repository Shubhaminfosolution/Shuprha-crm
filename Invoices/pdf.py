from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string


def load_css(name):
    path = finders.find(name)
    if not path:
        raise FileNotFoundError(f'Static file not found: {name}')
    with open(path, encoding='utf-8') as f:
        return f.read()


def render_invoice_pdf(invoice):
    html = render_to_string('invoice_pdf.html', {
        'invoice': invoice,
        'line_items': invoice.line_items.select_related('service_preset').all(),
        'company': settings.SHUPRHA_COMPANY,
        'css': load_css('css/invoice_pdf.css'),
    })
    from weasyprint import HTML   # imported here so a missing library gives a clean error
    return HTML(string=html).write_pdf()