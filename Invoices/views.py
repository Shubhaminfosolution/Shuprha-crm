import datetime

from django.conf import settings
from django.http import HttpResponse
from django.template.loader import render_to_string

from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import ServicePreset, Proposal, Invoice, LineItem
from .serializers import (
    ServicePresetSerializer, ProposalSerializer, InvoiceSerializer,
)
from .permissions import IsInternalStaff
from django.contrib.staticfiles import finders


def load_css(name):
    path = finders.find(name)
    if not path:
        raise FileNotFoundError(f'Static file not found: {name}')
    with open(path, encoding='utf-8') as f:
        return f.read()
      

class ServicePresetViewSet(viewsets.ModelViewSet):
    queryset = ServicePreset.objects.all()
    serializer_class = ServicePresetSerializer
    permission_classes = [IsInternalStaff]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)




class ProposalViewSet(viewsets.ModelViewSet):
    serializer_class = ProposalSerializer
    permission_classes = [IsInternalStaff]

    def get_queryset(self):
        qs = (Proposal.objects
              .select_related('lead')
              .prefetch_related('line_items'))
        status_param = self.request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def update(self, request, *args, **kwargs):
        if self.get_object().converted_to_invoice:
            return Response(
                {'detail': 'Converted proposals cannot be edited.'},
                status=status.HTTP_400_BAD_REQUEST)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if self.get_object().converted_to_invoice:
            return Response(
                {'detail': 'Converted proposals cannot be deleted.'},
                status=status.HTTP_400_BAD_REQUEST)
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def convert(self, request, pk=None):
        proposal = self.get_object()
        if proposal.converted_to_invoice:
            return Response({'detail': 'Already converted.'},
                            status=status.HTTP_400_BAD_REQUEST)

        due_date = request.data.get('due_date') or (
            datetime.date.today() + datetime.timedelta(days=15))

        with transaction.atomic():
            invoice = Invoice.objects.create(
                lead=proposal.lead, proposal=proposal, title=proposal.title,
                discount=proposal.discount, notes=proposal.notes,
                due_date=due_date, created_by=request.user)
            LineItem.objects.bulk_create([
                LineItem(invoice=invoice, service_preset=i.service_preset,
                         description=i.description, quantity=i.quantity,
                         unit_price=i.unit_price, order=i.order)
                for i in proposal.line_items.all()
            ])
            proposal.converted_to_invoice = True
            proposal.status = 'accepted'
            proposal.save()

        return Response(InvoiceSerializer(invoice).data,
                        status=status.HTTP_201_CREATED)


class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    permission_classes = [IsInternalStaff]

    def get_queryset(self):
        qs = (Invoice.objects
              .select_related('lead', 'proposal')
              .prefetch_related('line_items'))
        status_param = self.request.query_params.get('payment_status')
        if status_param:
            qs = qs.filter(payment_status=status_param)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_destroy(self, instance):
        with transaction.atomic():
            if instance.proposal:
                instance.proposal.converted_to_invoice = False
                instance.proposal.save()
            instance.delete()

    @action(detail=True, methods=['get'])
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        html = render_to_string('invoice_pdf.html', {
            'invoice': invoice,
            'line_items': invoice.line_items.select_related('service_preset').all(),
            'company': settings.SHUPRHA_COMPANY,
        })
        css = load_css('css/invoice.css')
        try:
            from weasyprint import HTML
            pdf_bytes = HTML(string=html).write_pdf()
        except (ImportError, OSError):
            return Response(
                {'detail': 'PDF generation is not available on this server.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{invoice.invoice_number}.pdf"'
        return response