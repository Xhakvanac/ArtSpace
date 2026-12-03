from django.contrib import admin
from .models import (
    PerfilCliente, LeadProspecto, InteraccionCRM, OportunidadPipeline,
    TicketSoporte, ProveedorArte, OrdenEnvioSCM, DetalleEnvioItem,
    IncidenciaLogistica, FacturaFiscalCFDI, LiquidacionArtistaERP,
    PolizaAsientoContable, ObraArte, TransaccionPago
)


@admin.register(TransaccionPago)
class TransaccionPagoAdmin(admin.ModelAdmin):
    list_display = ('folio_referencia', 'usuario', 'pasarela', 'entorno', 'estado', 'detalle_estado', 'monto', 'payment_id_externo', 'fecha_creacion')
    list_filter = ('estado', 'entorno', 'pasarela', 'metodo_pago')
    search_fields = ('folio_referencia', 'payment_id_externo', 'preference_id', 'usuario__username')
    readonly_fields = ('fecha_creacion', 'fecha_actualizacion')


@admin.register(OrdenEnvioSCM)
class OrdenEnvioSCMAdmin(admin.ModelAdmin):
    list_display = ('codigo_pedido', 'cliente_nombre', 'cliente_email', 'monto_total_venta', 'estado_logistico', 'id_externo_zoho', 'fecha_pedido')
    list_filter = ('estado_logistico', 'transportista')
    search_fields = ('codigo_pedido', 'cliente_nombre', 'cliente_email', 'numero_guia_awb', 'id_externo_zoho')


@admin.register(ObraArte)
class ObraArteAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'artista', 'categoria', 'precio_mxn', 'es_original_unica', 'vendida', 'fecha_subida')
    list_filter = ('categoria', 'es_original_unica', 'vendida')
    search_fields = ('titulo', 'artista')


@admin.register(PerfilCliente)
class PerfilClienteAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'rol', 'nivel_tier', 'puntos_fidelidad', 'rfc_fiscal')
    list_filter = ('rol', 'nivel_tier')
    search_fields = ('usuario__username', 'usuario__email', 'rfc_fiscal')


admin.site.register(LeadProspecto)
admin.site.register(InteraccionCRM)
admin.site.register(OportunidadPipeline)
admin.site.register(TicketSoporte)
admin.site.register(ProveedorArte)
admin.site.register(DetalleEnvioItem)
admin.site.register(IncidenciaLogistica)
admin.site.register(FacturaFiscalCFDI)
admin.site.register(LiquidacionArtistaERP)
admin.site.register(PolizaAsientoContable)
