"""
Capa de Negocio: Servicio de Pasarela de Pago con Mercado Pago (Entorno Sandbox / Pruebas).
Implementa:
1. Creación de Preferencias de Pago Checkout Pro (POST /checkout/preferences) hacia Mercado Pago.
2. Verificación server-side de pagos por ID (GET /v1/payments/{id}) para evitar manipulación en cliente.
3. Procesamiento de tarjetas de prueba (APRO, FUND, OTHE, EXPI, SECU, CALL, CONT) con códigos
   oficiales de aprobación y rechazo de Mercado Pago.
4. Validación estricta de datos fiscales y montos antes de invocar la pasarela.
"""

import logging
import os
import re
import uuid
from decimal import Decimal, InvalidOperation
import requests
from django.conf import settings

logger = logging.getLogger(__name__)

MP_API_BASE = "https://api.mercadopago.com"

# Catálogo oficial de códigos de estado/rechazo de Mercado Pago
MP_STATUS_MESSAGES = {
    'accredited': '¡Pago aprobado y acreditado exitosamente!',
    'pending_contingency': 'Tu pago está siendo procesado en revisión por Mercado Pago.',
    'pending_review_manual': 'Tu pago se encuentra en revisión de seguridad manual.',
    'cc_rejected_insufficient_amount': 'Pago rechazado: la tarjeta no cuenta con fondos suficientes (Código: FUND).',
    'cc_rejected_other_reason': 'Pago rechazado: el banco emisor rechazó la operación por error general (Código: OTHE).',
    'cc_rejected_bad_filled_date': 'Pago rechazado: fecha de vencimiento inválida o tarjeta expirada (Código: EXPI).',
    'cc_rejected_bad_filled_security_code': 'Pago rechazado: código de seguridad (CVV) incorrecto (Código: SECU).',
    'cc_rejected_call_for_authorize': 'Pago rechazado: debes autorizar el cargo ante tu banco emisor (Código: CALL).',
    'cc_rejected_bad_filled_card_number': 'Pago rechazado: verifica el número de tarjeta ingresado.',
    'cc_rejected_high_risk': 'Pago rechazado por el motor antifraude de la pasarela.',
}

# Mapeo oficial de nombres de titular de prueba de Mercado Pago Sandbox
MP_TEST_CARDHOLDER_RULES = {
    'APRO': ('APPROVED', 'accredited', 200),
    'CONT': ('IN_PROCESS', 'pending_contingency', 202),
    'FUND': ('REJECTED', 'cc_rejected_insufficient_amount', 402),
    'OTHE': ('REJECTED', 'cc_rejected_other_reason', 402),
    'EXPI': ('REJECTED', 'cc_rejected_bad_filled_date', 402),
    'SECU': ('REJECTED', 'cc_rejected_bad_filled_security_code', 402),
    'CALL': ('REJECTED', 'cc_rejected_call_for_authorize', 402),
}


class MercadoPagoService:
    """
    Orquestador de la pasarela de pago Mercado Pago en modo Sandbox.
    Separa completamente la lógica de cobro de la capa de presentación (views/templates)
    y de la capa de persistencia (models).
    """

    @staticmethod
    def get_access_token():
        return (getattr(settings, 'MP_ACCESS_TOKEN', '') or '').strip()

    @staticmethod
    def get_public_key():
        return (getattr(settings, 'MP_PUBLIC_KEY', '') or '').strip()

    @staticmethod
    def is_sandbox():
        return bool(getattr(settings, 'MP_SANDBOX_MODE', True))

    @classmethod
    def is_live_configured(cls):
        token = cls.get_access_token()
        return bool(token and not token.startswith('TEST-xxxx') and len(token) > 20)

    @staticmethod
    def validar_datos_checkout(data):
        """
        Valida y sanitiza los datos críticos enviados por el cliente antes de procesar un pago.
        Retorna (es_valido: bool, resultado_o_error: dict/str).
        """
        errores = []

        # 1. Monto válido y positivo
        try:
            monto = Decimal(str(data.get('total_pago', '0'))).quantize(Decimal('0.01'))
            if monto <= Decimal('0.00'):
                errores.append('El monto total debe ser mayor a $0.00 MXN.')
            if monto > Decimal('5000000.00'):
                errores.append('El monto excede el límite permitido por transacción en línea.')
        except (InvalidOperation, ValueError, TypeError):
            errores.append('Formato de monto total inválido.')
            monto = Decimal('0.00')

        # 2. Correo electrónico
        email = str(data.get('cliente_email', '')).strip()
        if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
            errores.append('El correo electrónico del comprador no tiene un formato válido.')

        # 3. Código Postal de 5 dígitos (México)
        cp = str(data.get('codigo_postal_fiscal', '90000')).strip()
        if not re.match(r'^\d{5}$', cp):
            errores.append('El Código Postal fiscal debe contener exactamente 5 dígitos numéricos.')

        # 4. RFC (12 o 13 caracteres alfanuméricos)
        rfc = str(data.get('rfc', 'XAXX010101000')).strip().upper()
        if not re.match(r'^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$', rfc):
            errores.append('El RFC receptor no cumple con la estructura oficial del SAT (12 o 13 caracteres).')

        # 5. Aceptación de términos y aviso de privacidad
        acepta_legal = data.get('acepta_terminos', True)
        if acepta_legal is False or str(acepta_legal).lower() in ('false', '0', 'no'):
            errores.append('Debes aceptar el Aviso de Privacidad y los Términos y Condiciones para continuar.')

        if errores:
            return False, ' '.join(errores)

        return True, {
            'monto': monto,
            'email': email,
            'cp': cp,
            'rfc': rfc,
            'cliente_nombre': str(data.get('cliente_nombre', 'Coleccionista ARTSPACE')).strip()[:120],
            'razon_social': str(data.get('razon_social', 'PÚBLICO EN GENERAL')).strip()[:150],
            'direccion': str(data.get('direccion', 'Envío Asegurado DHL Express')).strip()[:250],
            'obra_titulo': str(data.get('obra_titulo', 'Obra de Arte ARTSPACE')).strip()[:150],
            'obra_tipo': str(data.get('obra_tipo', 'ORIGINAL_UNICA')).strip()[:30],
        }

    @classmethod
    def crear_preferencia_checkout_pro(cls, folio_referencia, titulo_obra, monto_mxn, payer_email, payer_name, base_url):
        """
        Invoca POST /checkout/preferences en Mercado Pago Sandbox para obtener una URL segura
        de pago (sandbox_init_point / init_point).
        """
        token = cls.get_access_token()
        clean_base = base_url.rstrip('/')
        return_url = f"{clean_base}/pago/mercadopago/retorno/"

        # En Modo Sandbox de Mercado Pago (vendedor test_user), enviar un correo real (ej. gmail/tecnm)
        # provoca el error "Oh, no, algo anduvo mal." porque no se pueden mezclar cuentas reales y de prueba.
        mp_payer_email = payer_email
        if cls.is_sandbox() and not str(payer_email).lower().endswith('@testuser.com'):
            mp_payer_email = os.getenv('MP_TEST_BUYER_EMAIL', 'test_user_9083838871288244097@testuser.com')

        payload = {
            "items": [
                {
                    "id": folio_referencia,
                    "title": f"ARTSPACE: {titulo_obra}"[:250],
                    "description": f"Adquisición de obra de arte con certificado COA y logística asegurada (Folio {folio_referencia})",
                    "category_id": "art",
                    "quantity": 1,
                    "currency_id": "MXN",
                    "unit_price": float(monto_mxn),
                }
            ],
            "payer": {
                "name": payer_name,
                "email": mp_payer_email,
            },
            "back_urls": {
                "success": f"{return_url}?expected=approved",
                "failure": f"{return_url}?expected=rejected",
                "pending": f"{return_url}?expected=pending",
            },
            "external_reference": folio_referencia,
            "statement_descriptor": "ARTSPACE",
            "binary_mode": False,
        }

        # Mercado Pago solo permite auto_return y notification_url cuando la URL pública es HTTPS
        if clean_base.startswith('https://'):
            payload["auto_return"] = "approved"
            payload["notification_url"] = f"{clean_base}/api/v1/payments/mp/webhook/"

        if not cls.is_live_configured():
            sim_pref_id = f"MP-SANDBOX-PREF-{uuid.uuid4().hex[:12].upper()}"
            return {
                'ok': True,
                'live': False,
                'entorno': 'SANDBOX_SIMULADO',
                'preference_id': sim_pref_id,
                'checkout_url': f"{clean_base}/pago/mercadopago/sandbox-checkout/{folio_referencia}/",
                'mensaje': 'Preferencia creada en modo Sandbox Local (configura MP_ACCESS_TOKEN en .env o Render para conectar con el panel en vivo de Mercado Pago).'
            }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": folio_referencia,
        }

        try:
            resp = requests.post(
                f"{MP_API_BASE}/checkout/preferences",
                json=payload,
                headers=headers,
                timeout=15
            )
            if resp.status_code in (200, 201):
                body = resp.json()
                # Con cuentas de prueba modernas (token APP_USR- de test_user), Mercado Pago exige usar init_point.
                # Con tokens legacy TEST-, se utiliza sandbox_init_point.
                if token.startswith('TEST-') and cls.is_sandbox():
                    checkout_url = body.get('sandbox_init_point') or body.get('init_point')
                else:
                    checkout_url = body.get('init_point') or body.get('sandbox_init_point')
                logger.info(f"MP CHECKOUT PRO SUCCESS: Preferencia {body.get('id')} creada para {folio_referencia}.")
                return {
                    'ok': True,
                    'live': True,
                    'entorno': 'SANDBOX_LIVE',
                    'preference_id': body.get('id'),
                    'init_point': body.get('init_point'),
                    'sandbox_init_point': body.get('sandbox_init_point'),
                    'checkout_url': checkout_url,
                }
            else:
                logger.error(f"MP API ERROR ({resp.status_code}): {resp.text}")
                return {
                    'ok': False,
                    'live': True,
                    'codigo_http': resp.status_code,
                    'error': f"Mercado Pago rechazó la preferencia ({resp.status_code}): {resp.text[:300]}"
                }
        except requests.RequestException as exc:
            logger.error(f"MP CONNECTION ERROR: {exc}")
            return {
                'ok': False,
                'live': True,
                'error': f"Error de conexión con la API de Mercado Pago: {str(exc)}"
            }

    @classmethod
    def consultar_pago_por_id(cls, payment_id):
        """
        Verifica el estado auténtico de un pago directamente contra GET /v1/payments/{id}
        en los servidores de Mercado Pago (mitigación de falsificación de parámetros en cliente).
        """
        if not payment_id or not cls.is_live_configured():
            return None

        headers = {"Authorization": f"Bearer {cls.get_access_token()}"}
        try:
            resp = requests.get(f"{MP_API_BASE}/v1/payments/{payment_id}", headers=headers, timeout=12)
            if resp.status_code == 200:
                return resp.json()
            logger.warning(f"MP VERIFY WARNING ({resp.status_code}): {resp.text[:250]}")
        except requests.RequestException as exc:
            logger.error(f"MP VERIFY ERROR: {exc}")
        return None

    @classmethod
    def evaluar_tarjeta_sandbox(cls, card_number, cardholder_name, cvv, exp_date):
        """
        Evalúa tarjetas oficiales de prueba de Mercado Pago Sandbox:
        - Titular 'APRO' (o tarjeta válida estándar) -> Aprobado
        - Titular 'FUND' o terminación 0002 -> Rechazado por fondos insuficientes
        - Titular 'OTHE' o terminación 0004 -> Rechazado por error general
        - Titular 'EXPI' -> Rechazado por fecha de vencimiento
        - Titular 'SECU' -> Rechazado por CVV inválido
        - Titular 'CALL' -> Rechazado, requiere autorización bancaria
        - Titular 'CONT' -> En proceso de revisión
        """
        digits = re.sub(r'\D', '', str(card_number or ''))
        holder_upper = str(cardholder_name or '').strip().upper()
        cvv_digits = re.sub(r'\D', '', str(cvv or ''))

        if len(digits) < 13 or len(digits) > 19:
            return {
                'estado': 'REJECTED',
                'status_detail': 'cc_rejected_bad_filled_card_number',
                'http_status': 402,
                'mensaje': MP_STATUS_MESSAGES['cc_rejected_bad_filled_card_number'],
            }

        if len(cvv_digits) < 3 or len(cvv_digits) > 4:
            return {
                'estado': 'REJECTED',
                'status_detail': 'cc_rejected_bad_filled_security_code',
                'http_status': 402,
                'mensaje': MP_STATUS_MESSAGES['cc_rejected_bad_filled_security_code'],
            }

        # Revisar códigos oficiales de titular de Mercado Pago Sandbox
        for code, (estado, detail, http_code) in MP_TEST_CARDHOLDER_RULES.items():
            if code in holder_upper.split() or holder_upper == code:
                return {
                    'estado': estado,
                    'status_detail': detail,
                    'http_status': http_code,
                    'mensaje': MP_STATUS_MESSAGES.get(detail, 'Estado procesado por Mercado Pago Sandbox.'),
                }

        # Reglas rápidas por terminación de tarjeta de prueba (ej. rechazo de prueba)
        if digits.endswith('0002') or digits.endswith('9995'):
            detail = 'cc_rejected_insufficient_amount'
            return {
                'estado': 'REJECTED',
                'status_detail': detail,
                'http_status': 402,
                'mensaje': MP_STATUS_MESSAGES[detail],
            }
        if digits.endswith('0004') or digits.endswith('9999'):
            detail = 'cc_rejected_other_reason'
            return {
                'estado': 'REJECTED',
                'status_detail': detail,
                'http_status': 402,
                'mensaje': MP_STATUS_MESSAGES[detail],
            }

        # Aprobación por defecto en tarjeta válida de prueba
        return {
            'estado': 'APPROVED',
            'status_detail': 'accredited',
            'http_status': 200,
            'mensaje': MP_STATUS_MESSAGES['accredited'],
        }

    @staticmethod
    def traducir_detalle_estado(status_detail):
        return MP_STATUS_MESSAGES.get(
            status_detail,
            f"Resultado reportado por Mercado Pago ({status_detail or 'sin_detalle'})."
        )
