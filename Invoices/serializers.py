from django.db import transaction
from rest_framework import serializers

from Leads.models import Lead
from .models import ServicePreset, Proposal, Invoice, LineItem


class ServicePresetSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServicePreset
        fields = ['id', 'name', 'description', 'default_rate',
                  'is_active', 'created_at']
        read_only_fields = ['id', 'created_at']


class LineItemSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = LineItem
        fields = ['id', 'service_preset', 'description',
                  'quantity', 'unit_price', 'amount', 'order']
        read_only_fields = ['id']

class DocumentSerializerBase(serializers.ModelSerializer):
    parent_field = None  # 'proposal' or 'invoice', set in subclasses

    line_items = LineItemSerializer(many=True)
    lead = serializers.PrimaryKeyRelatedField(
        queryset=Lead.objects.filter(is_deleted=False)
    )
    lead_name = serializers.SerializerMethodField()
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    def get_lead_name(self, obj):
        return f"{obj.lead.first_name} {obj.lead.last_name}".strip()

    def validate_line_items(self, value):
        if not value:
            raise serializers.ValidationError('At least one line item is required.')
        return value

    def _replace_items(self, obj, items):
        obj.line_items.all().delete()
        LineItem.objects.bulk_create([
            LineItem(**{self.parent_field: obj}, **item) for item in items
        ])

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop('line_items')
        obj = super().create(validated_data)
        self._replace_items(obj, items)
        return obj

    @transaction.atomic
    def update(self, instance, validated_data):
        items = validated_data.pop('line_items', None)
        obj = super().update(instance, validated_data)
        if items is not None:
            self._replace_items(obj, items)
        return obj


class ProposalSerializer(DocumentSerializerBase):
    parent_field = 'proposal'

    class Meta:
        model = Proposal
        fields = ['id', 'proposal_number', 'lead', 'lead_name', 'title', 'status',
                  'issue_date', 'valid_until', 'discount', 'notes',
                  'line_items', 'subtotal', 'total',
                  'converted_to_invoice', 'created_at']
        read_only_fields = ['id', 'proposal_number', 'converted_to_invoice', 'created_at']




class InvoiceSerializer(DocumentSerializerBase):
    parent_field = 'invoice'
    balance_due = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = ['id', 'invoice_number', 'lead', 'lead_name', 'proposal', 'title',
                  'payment_status', 'issue_date', 'due_date', 'discount',
                  'amount_paid', 'notes', 'line_items',
                  'subtotal', 'total', 'balance_due', 'created_at']
        read_only_fields = ['id', 'invoice_number', 'proposal', 'created_at']