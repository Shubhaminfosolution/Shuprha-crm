from django.contrib import admin
from .models import ServicePreset, Proposal, Invoice, LineItem
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.urls import path, reverse
from django.utils.html import format_html
from .pdf import render_invoice_pdf





# ── Line item inlines ──────────────────────────────────────
class ProposalLineItemInline(admin.TabularInline):
    model  = LineItem
    fields = ['service_preset', 'description', 'quantity', 'unit_price', 'order']
    extra  = 1
    fk_name = 'proposal'


class InvoiceLineItemInline(admin.TabularInline):
    model  = LineItem
    fields = ['service_preset', 'description', 'quantity', 'unit_price', 'order']
    extra  = 1
    fk_name = 'invoice'


# ── Service Preset ─────────────────────────────────────────
@admin.register(ServicePreset)
class ServicePresetAdmin(admin.ModelAdmin):
    list_display  = ['name', 'default_rate', 'is_active', 'created_at']
    list_filter   = ['is_active']
    search_fields = ['name']


# ── Proposal ───────────────────────────────────────────────
@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display  = ['proposal_number', 'title', 'lead', 'status',
                     'issue_date', 'valid_until', 'converted_to_invoice']
    list_filter   = ['status', 'converted_to_invoice', 'issue_date']
    search_fields = ['proposal_number', 'title', 'lead__first_name']
    readonly_fields = ['proposal_number', 'created_at', 'updated_at']
    inlines       = [ProposalLineItemInline]


# ── Invoice ────────────────────────────────────────────────
@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display  = ['invoice_number', 'title', 'lead', 'payment_status',
                     'issue_date', 'due_date', 'amount_paid', 'download_pdf']
    list_filter   = ['payment_status', 'issue_date']
    search_fields = ['invoice_number', 'title', 'lead__first_name']
    readonly_fields = ['invoice_number', 'created_at', 'updated_at']
    inlines       = [InvoiceLineItemInline]

    def get_urls(self):
        custom = [
            path('<int:pk>/pdf/',
                 self.admin_site.admin_view(self.pdf_view),
                 name='invoices_invoice_pdf'),
        ]
        return custom + super().get_urls()

    def pdf_view(self, request, pk):
        invoice = self.get_object(request, str(pk))
        if invoice is None:
            raise Http404
        if not self.has_view_permission(request, invoice):
            raise PermissionDenied
        try:
            pdf = render_invoice_pdf(invoice)
        except (ImportError, OSError):
            return HttpResponse('PDF generation is not available on this server.', status=500)
        response = HttpResponse(pdf, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{invoice.invoice_number}.pdf"'
        return response

    @admin.display(description='PDF')
    def download_pdf(self, obj):
        url = reverse('admin:invoices_invoice_pdf', args=[obj.pk])
        return format_html('<a href="{}">Download</a>', url)