from rest_framework.routers import DefaultRouter
from .views import ServicePresetViewSet, ProposalViewSet, InvoiceViewSet

router = DefaultRouter()
router.register('service-presets', ServicePresetViewSet, basename='service-preset')
router.register('proposals', ProposalViewSet, basename='proposal')
router.register('invoices', InvoiceViewSet, basename='invoice')

urlpatterns = router.urls