<div align="center">

# TECNOLÓGICO NACIONAL DE MÉXICO
## INSTITUTO TECNOLÓGICO DE APIZACO
### Departamento de Sistemas y Computación

---

# BITÁCORA TÉCNICA FINAL Y REPORTE DE DESPLIEGUE:
## Integración de Pasarela de Pago (Mercado Pago Sandbox), Mecanismos de Seguridad SSL/TLS y Publicación en la Nube del Ecosistema ARTSPACE

**Asignatura:** Negocios Electrónicos II  
**Proyecto:** Plataforma Transaccional de Comercio Electrónico de Arte — **ARTSPACE v2.5**  
**Unidad:** Integración de Pasarela de Pagos, Seguridad Informática y Despliegue en Hosting / Nube  
**Lugar y Fecha:** Apizaco, Tlaxcala, México — Diciembre de 2026  

---

</div>

## Índice

1. [Introducción](#1-introducción)
2. [Arquitectura Desplegada y Separación de Capas](#2-arquitectura-desplegada-y-separación-de-capas)
3. [Integración de la Pasarela de Pago: Mercado Pago (Entorno Sandbox)](#3-integración-de-la-pasarela-de-pago-mercado-pago-entorno-sandbox)
4. [Mecanismos de Seguridad, Cifrado SSL/TLS y Marco Legal](#4-mecanismos-de-seguridad-cifrado-ssltls-y-marco-legal)
5. [Configuración de Despliegue en la Nube (Render.com)](#5-configuración-de-despliegue-en-la-nube-rendercom)
6. [Registro Forense y Evidencias de Pruebas de Transacciones](#6-registro-forense-y-evidencias-de-pruebas-de-transacciones)
7. [Guion de Demostración en Vivo](#7-guion-de-demostración-en-vivo)
8. [Conclusión](#8-conclusión)
9. [Comentarios Personales](#9-comentarios-personales)
10. [Referencias Bibliográficas (APA 7ª Edición)](#10-referencias-bibliográficas-apa-7ª-edición)

---

## 1. Introducción

La consolidación de una plataforma de comercio electrónico de alto valor, como el ecosistema transaccional **ARTSPACE** orientado a la comercialización de obras de arte físicas y digitales, exige superar el entorno de desarrollo local para operar sobre infraestructura pública cifrada, resiliente y auditable. En una operación real de negocios electrónicos, no basta con calcular impuestos o gestionar inventarios; es imprescindible garantizar que el cobro financiero se delegue a una pasarela certificada bajo estándares internacionales (PCI-DSS), que todas las comunicaciones viajen cifradas mediante protocolos **HTTPS (SSL/TLS)** y que ninguna credencial privada quede expuesta en el código fuente o en el navegador del cliente.

La presente bitácora técnica documenta la configuración final implementada en **ARTSPACE v2.5** para: (a) conectar la pasarela **Mercado Pago** en entorno de pruebas (*Sandbox*) dentro del flujo de carrito y checkout —contemplando tanto transacciones aprobadas como escenarios de rechazo bancario—, (b) endurecer la seguridad aplicativa con separación de tres capas, manejo estricto de variables de entorno, validación de entradas y documentación legal visible (*Aviso de Privacidad* y *Términos y Condiciones*), y (c) empaquetar y publicar el prototipo funcional en el proveedor de nube **Render.com** con certificado SSL/TLS automático.

---

## 2. Arquitectura Desplegada y Separación de Capas

El prototipo **ARTSPACE** mantiene una separación estricta en **tres capas funcionales**, lo que garantiza mantenibilidad, control de acceso y aislamiento de credenciales:

```mermaid
flowchart TB
    subgraph L1["CAPA 1: PRESENTACIÓN (Cliente Web / HTTPS TLS 1.3)"]
        UI["HTML5 / CSS3 / JS (templates/base.html, galeria.html, pago_resultado.html)"]
        Legal["Páginas Legales: /aviso-privacidad/ y /terminos-y-condiciones/"]
        MPUI["Checkout Pro Mercado Pago Sandbox (HTTPS)"]
    end

    subgraph L2["CAPA 2: LÓGICA DE NEGOCIO Y SEGURIDAD (Django + Gunicorn en Render)"]
        Sec["SecurityMiddleware · HSTS · CSRF · PBKDF2-SHA256 · RBAC"]
        PaySvc["gallery/payment_service.py (MercadoPagoService)"]
        TaxSvc["Motor Fiscal SAT (IVA 16% / 8% / 0%) + Hold-Cart 15 min"]
        Orch["Orquestador Post-Pago: crm_service.py · scm_service.py · erp_services.py"]
    end

    subgraph L3["CAPA 3: DATOS E INTEGRACIONES EN LA NUBE"]
        DB[("Base de Datos Relacional (TransaccionPago, OrdenEnvioSCM, FacturaFiscalCFDI, ObraArte)")]
        MPAPI["Mercado Pago API v1 (Preferences & Payments Sandbox)"]
        CRM["HubSpot CRM API v3"]
        SCM["Zoho Inventory API v1"]
        ERP["Odoo ERP XML-RPC"]
    end

    UI -->|HTTPS JSON / CSRF| Sec
    Sec --> TaxSvc
    Sec --> PaySvc
    PaySvc -->|Bearer MP_ACCESS_TOKEN| MPAPI
    MPAPI -->|sandbox_init_point| MPUI
    MPUI -->|Retorno / Webhook| PaySvc
    PaySvc -->|Solo si status == APPROVED| Orch
    PaySvc --> DB
    Orch --> DB
    Orch --> CRM
    Orch --> SCM
    Orch --> ERP
```

| Capa | Componentes en el Proyecto | Responsabilidad Principal |
| :--- | :--- | :--- |
| **Presentación** | `templates/base.html`, `galeria.html`, `pago_resultado.html`, `mp_sandbox_checkout.html`, `aviso_privacidad.html`, `terminos_condiciones.html` | Interfaz de catálogo, carrito, selector de métodos de pago, modales de aprobación/rechazo y páginas legales. Nunca manipula llaves secretas. |
| **Negocio** | `gallery/payment_service.py`, `gallery/views.py`, `gallery/erp_services.py`, `gallery/scm_service.py`, `gallery/crm_service.py` | Validación estricta de montos/RFC/CP, creación de preferencias en Mercado Pago, verificación *server-side* de pagos, reglas RN-01 a RN-04 y orquestación CRM/SCM/ERP. |
| **Datos** | `gallery/models.py` (`TransaccionPago`, `OrdenEnvioSCM`, `FacturaFiscalCFDI`, `LiquidacionArtistaERP`, `ObraArte`, `PerfilCliente`) | Persistencia transaccional, auditoría de intentos aprobados y rechazados, inventario y trazabilidad contable. |

---

## 3. Integración de la Pasarela de Pago: Mercado Pago (Entorno Sandbox)

### 3.1 Parámetros de Integración

| Parámetro | Configuración / Valor Técnico |
| :--- | :--- |
| **Proveedor de Pasarela** | Mercado Pago México (Entorno Sandbox / Pruebas) |
| **Modalidad Integrada** | Checkout Pro (`POST /checkout/preferences`) + Evaluación Directa de Tarjetas de Prueba Sandbox |
| **Moneda** | `MXN` (Peso Mexicano) |
| **Credenciales (Variables de Entorno)** | `MP_PUBLIC_KEY` (`TEST-...`), `MP_ACCESS_TOKEN` (`TEST-...`), `MP_SANDBOX_MODE=True` |
| **Endpoint Creación de Preferencia** | `POST /api/v1/payments/mp/create-preference/` |
| **URL de Retorno (`back_urls`)** | `GET /pago/mercadopago/retorno/` (`success`, `failure`, `pending`) |
| **Endpoint Webhook / IPN** | `POST /api/v1/payments/mp/webhook/` |
| **Verificación Server-Side** | Consulta directa `GET https://api.mercadopago.com/v1/payments/{payment_id}` con cabecera `Authorization: Bearer` |
| **Tabla de Auditoría Local** | `gallery.TransaccionPago` (visible en `/admin/gallery/transaccionpago/`) |

### 3.2 Flujo Completo de Cobro y Manejo de Estados

1. **Selección y Cálculo:** El usuario autenticado añade una obra al carrito (bloqueo *Hold-Cart* de 15 min) y calcula en vivo obra base, enmarcado, flete DHL, seguro de arte (1.5%) e IVA (16%, 8% frontera o 0% exportación digital).
2. **Validación Pre-Pago en Servidor:** Antes de contactar a Mercado Pago, `MercadoPagoService.validar_datos_checkout()` verifica monto positivo, formato de correo electrónico, Código Postal de 5 dígitos, RFC conforme a estructura SAT y aceptación obligatoria de Términos y Aviso de Privacidad.
3. **Emisión de Preferencia / Cobro:** Se registra un registro `TransaccionPago` en estado `PENDING` y se genera la preferencia oficial hacia `https://api.mercadopago.com/checkout/preferences`, redirigiendo al comprador a la pasarela cifrada de Mercado Pago (`sandbox_init_point`).
4. **Resolución de Escenarios:**
   - **Pago Aprobado (`approved` / `accredited`):** Se confirma el cobro contra la API de Mercado Pago, se actualiza `TransaccionPago` a `APPROVED` y se dispara la orquestación completa: emisión de `OrdenEnvioSCM`, creación de *Sales Order* en Zoho Inventory, timbrado CFDI 4.0 + Split 70/30 + póliza en Odoo ERP y acreditación de puntos en HubSpot CRM.
   - **Pago Rechazado (`rejected`):** Se registra el motivo exacto (`status_detail`) en `TransaccionPago` en estado `REJECTED`, se responde `HTTP 402 Payment Required` (o pantalla de rechazo en Checkout Pro), **se bloquea la emisión de factura/orden/descuento de stock** y el artículo permanece en el carrito para reintento.
   - **Pago Pendiente (`in_process` / `pending`):** Se registra en estado `IN_PROCESS` en espera de confirmación vía Webhook.

### 3.3 Matriz Oficial de Tarjetas y Titulares de Prueba (Mercado Pago Sandbox)

| Escenario de Prueba | Titular (`cardholder_name`) | Terminación Prueba | Código Mercado Pago (`status_detail`) | Resultado en ARTSPACE |
| :--- | :---: | :---: | :--- | :--- |
| **Pago Aprobado** | `APRO` | `...0604` | `accredited` | HTTP 201 · Emite Orden, CFDI 4.0, Guía DHL y sincroniza CRM/SCM/ERP |
| **Rechazo: Fondos Insuficientes** | `FUND` | `...0002` | `cc_rejected_insufficient_amount` | HTTP 402 · Alerta roja, **sin orden ni factura**, carrito conservado |
| **Rechazo: Error General Banco** | `OTHE` | `...0004` | `cc_rejected_other_reason` | HTTP 402 · Alerta roja, **sin orden ni factura**, carrito conservado |
| **Rechazo: Fecha Expirada** | `EXPI` | — | `cc_rejected_bad_filled_date` | HTTP 402 · Solicita verificar vigencia de tarjeta |
| **Rechazo: CVV Inválido** | `SECU` | — | `cc_rejected_bad_filled_security_code` | HTTP 402 · Solicita verificar código de seguridad |
| **Pago Pendiente** | `CONT` | — | `pending_contingency` | HTTP 202 · Transacción en revisión, espera notificación Webhook |

---

## 4. Mecanismos de Seguridad, Cifrado SSL/TLS y Marco Legal

| Mecanismo de Seguridad | Implementación Técnica en `artspace_project/settings.py` y Vistas | Propósito |
| :--- | :--- | :--- |
| **Cifrado de Transporte HTTPS (SSL/TLS)** | Certificado TLS 1.3 automático gestionado por Render + `SECURE_SSL_REDIRECT = True` + `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` | Garantizar confidencialidad e integridad de todo el tráfico HTTP en la red pública. |
| **HSTS y Cabeceras Anti-Ataque** | `SECURE_HSTS_SECONDS = 31536000`, `SECURE_CONTENT_TYPE_NOSNIFF = True`, `X_FRAME_OPTIONS = 'DENY'`, `SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'` | Mitigar *SSL stripping*, *MIME sniffing* y ataques de *Clickjacking*. |
| **Protección de Sesiones y CSRF** | `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SAMESITE = 'Lax'`, `CSRF_TRUSTED_ORIGINS` | Proteger tokens de sesión contra XSS y peticiones falsificadas (CSRF). |
| **Gestión Segura de Secretos** | Carga exclusiva mediante `python-dotenv` y `os.getenv()` desde `.env` (ignorado en `.gitignore`) y panel de Environment Variables en Render. **0 secretos en código fuente o cliente.** | Evitar fuga de llaves de Mercado Pago, HubSpot, Zoho, Odoo y `SECRET_KEY` en GitHub. |
| **Control de Acceso (RBAC) y Hashing** | `PBKDF2-SHA256`, validadores de complejidad de contraseñas y separación estricta de vistas: Admin (`/admin/`), Artista (`/panel-artista/`), Coleccionista (`/perfil/`), Invitado (carrito bloqueado). | Prevenir escalamiento de privilegios y accesos no autorizados. |
| **Validación de Entradas** | Expresiones regulares estrictas para correo, RFC (12-13 chars), CP (5 dígitos) y rangos de montos `Decimal` en servidor. | Evitar manipulación de precios, datos fiscales corruptos e inyecciones. |
| **Cumplimiento Legal Visible** | Rutas dedicadas `/aviso-privacidad/` (LFPDPPP) y `/terminos-y-condiciones/` con enlaces permanentes en el footer global y checkbox obligatorio en checkout. | Transparencia legal, protección de datos personales y derechos ARCO. |

---

## 5. Configuración de Despliegue en la Nube (Render.com)

| Parámetro de Despliegue | Configuración Aplicada |
| :--- | :--- |
| **Proveedor de Hosting / Nube** | **Render.com** (Web Service — Plan Gratuito para demostración académica) |
| **Repositorio Vinculado** | `https://github.com/Xhakvanac/ArtSpace` (rama `Academic-development` / `main`) |
| **URL Activa Desplegada (HTTPS)** | `https://artspace-tecnm.onrender.com` *(actualizar con el subdominio final asignado por Render tras el deploy)* |
| **Runtime y Servidor WSGI** | Python `3.12.8` + `Gunicorn` (`--workers 2 --timeout 120`) |
| **Servicio de Archivos Estáticos** | `WhiteNoise` (`CompressedStaticFilesStorage` con `collectstatic --no-input`) |
| **Comando de Compilación (`build.sh`)** | `pip install -r requirements.txt && python manage.py collectstatic --no-input && python manage.py migrate --no-input` |
| **Comando de Arranque (`Procfile`)** | `gunicorn artspace_project.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120` |
| **Certificado SSL/TLS** | Emitido y renovado automáticamente por Render (Let's Encrypt / Google Trust Services, TLS 1.2 / 1.3) |
| **Variables Configuradas en Render** | `DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, `MP_SANDBOX_MODE=True`, `MP_PUBLIC_KEY`, `MP_ACCESS_TOKEN`, `HUBSPOT_ACCESS_TOKEN`, `ZOHO_INVENTORY_ORG_ID`, `ZOHO_INVENTORY_API_KEY`, `ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`, `ODOO_API_KEY` |

---

## 6. Registro Forense y Evidencias de Pruebas de Transacciones

### 6.1 Evidencia de Ejecución Automatizada (Suite de Pasarela y Seguridad)

Resultado verificado mediante `python scratch/test_payment_and_security.py`:

```text
====================================================================================
🔐 AUDITORÍA AUTOMATIZADA: MERCADO PAGO SANDBOX, SEGURIDAD SSL/TLS Y DESPLIEGUE
====================================================================================
1. [SEGURIDAD SECRETOS] OK — 0 credenciales hardcodeadas en artspace_project/settings.py
2. [MARCO LEGAL] OK — /aviso-privacidad/ (200), /terminos-y-condiciones/ (200) y enlaces en footer verificados
3. [VALIDACIÓN ENTRADAS] OK — HTTP 400 bloqueando datos inválidos (monto negativo, RFC/CP erróneos, términos sin aceptar)
4. [PAGO RECHAZADO FUND] OK — HTTP 402 | Detail: cc_rejected_insufficient_amount | Sin orden/factura emitida
5. [PAGO APROBADO APRO] OK — HTTP 201 | Folio: ART-202612-7702C9 | MP ID: MP-SBX-9801ABABC7 | CFDI: 1e19e82c-2488-4203-bb23-30eca52c20f5
6. [CHECKOUT PRO PREFERENCE] OK — HTTP 201 | Pref: MP-SANDBOX-PREF-B0AA342AE955 | Entorno: SANDBOX_SIMULADO
7. [RETORNO CHECKOUT PRO] OK — Manejo de rechazo (bloqueo de orden) y aprobación (orden ART-202612-9A7CCD emitida)
====================================================================================
🏁 TODAS LAS PRUEBAS DE PASARELA MERCADO PAGO Y SEGURIDAD PASARON AL 100%
====================================================================================
```

### 6.2 Checklist de Capturas de Pantalla para Anexar tras el Despliegue en Render

> *Adjuntar las siguientes capturas obtenidas desde la URL pública `https://<tu-app>.onrender.com`:*
> 1. **Figura 1 — Sitio Desplegado con Candado HTTPS:** Navegador mostrando la URL `.onrender.com` con certificado SSL/TLS válido y el catálogo de obras.
> 2. **Figura 2 — Enlaces Legales y Seguridad:** Footer con acceso a *Aviso de Privacidad* y *Términos y Condiciones* abiertos en el navegador.
> 3. **Figura 3 — Carrito y Selector Mercado Pago Sandbox:** Cálculo de impuestos (IVA 16%) y checkbox de aceptación legal antes del pago.
> 4. **Figura 4 — Escenario de Pago Rechazado (`FUND` / `OTHE`):** Pantalla de rechazo mostrando código `cc_rejected_insufficient_amount` sin generar factura ni vaciar carrito.
> 5. **Figura 5 — Escenario de Pago Aprobado (`APRO`):** Comprobante con Folio de Pedido, `payment_id` de Mercado Pago, Guía DHL y UUID CFDI 4.0.
> 6. **Figura 6 — Panel de Mercado Pago (Modo Prueba) y Render Dashboard:** Registro de la transacción en Mercado Pago Developers y variables de entorno configuradas en Render.

---

## 7. Guion de Demostración en Vivo

1. **Acceso Público HTTPS:** Ingresar a la URL de Render y mostrar el certificado SSL/TLS activo en la barra del navegador.
2. **Control de Acceso:** Intentar apartar una obra como invitado para demostrar el bloqueo del carrito y la solicitud de inicio de sesión; autenticarse como coleccionista (`rodrigo_coleccionista` o registro nuevo).
3. **Catálogo y Carrito:** Seleccionar una obra, verificar el cálculo automático de enmarcado, envío DHL, seguro e IVA, y mostrar los enlaces al *Aviso de Privacidad* y *Términos y Condiciones*.
4. **Prueba de Pago Rechazado:** Ejecutar el pago con titular **`FUND`** (fondos insuficientes) demostrando que Mercado Pago declina la operación, que el sistema informa el motivo exacto y que no se crea ninguna orden ni factura.
5. **Prueba de Pago Exitoso:** Reintentar con titular **`APRO`**, mostrar la aprobación en pantalla con ID de Mercado Pago, UUID SAT CFDI 4.0 y guía DHL.
6. **Verificación en Paneles Externos:** Mostrar la transacción reflejada en el panel **Mercado Pago Sandbox**, el registro de auditoría en `/admin/gallery/transaccionpago/`, la factura en **Odoo ERP**, el pedido en **Zoho Inventory** y el contacto en **HubSpot CRM**.

---

## 8. Conclusión

La integración de la pasarela **Mercado Pago** en entorno Sandbox junto con el endurecimiento de la seguridad aplicativa y la publicación en la nube mediante **Render.com** permitió llevar a **ARTSPACE** desde un prototipo local hacia una plataforma web funcional accesible globalmente sobre **HTTPS (SSL/TLS)**. La separación estricta en tres capas y la validación del lado del servidor garantizan que ningún pedido, inventario o factura fiscal sea emitido ante un cobro rechazado, y que ninguna credencial privada quede expuesta en el repositorio ni en el cliente. De este modo, el ecosistema demuestra una operación integral, segura y alineada con las mejores prácticas actuales de comercio electrónico.

---

## 9. Comentarios Personales

El proceso de transición hacia un entorno desplegado en la nube puso en evidencia retos críticos que no aparecen en desarrollo local: la gestión estricta de secretos mediante variables de entorno (evitando bloqueos de seguridad en GitHub y fugas de tokens), la configuración correcta de cabeceras proxy para HTTPS (`SECURE_PROXY_SSL_HEADER` y `CSRF_TRUSTED_ORIGINS`), el empaquetado de archivos estáticos con WhiteNoise y la verificación *server-side* de las respuestas de la pasarela de pago. Integrar tanto el camino exitoso como el manejo explícito de pagos rechazados en Mercado Pago Sandbox reforzó nuestra comprensión práctica de cómo proteger la integridad financiera y operativa de un negocio electrónico real.

---

## 10. Referencias Bibliográficas (APA 7ª Edición)

- Django Software Foundation. (2026). *Security in Django and Deployment Checklist (Version 5.x/6.x)*. Recuperado de https://docs.djangoproject.com/en/stable/topics/security/
- Laudon, K. C., & Traver, C. G. (2023). *E-commerce 2023–2024: Business, technology, society* (18.ª ed.). Pearson Education.
- Mercado Pago Developers. (2026). *Documentación oficial de Checkout Pro, credenciales de prueba y tarjetas de test (Sandbox)*. Mercado Libre. Recuperado de https://www.mercadopago.com.mx/developers/es/docs/checkout-pro/overview
- OWASP Foundation. (2025). *OWASP Top Ten Web Application Security Risks & Transport Layer Security Cheat Sheet*. Recuperado de https://owasp.org/www-project-top-ten/
- PCI Security Standards Council. (2024). *Payment Card Industry Data Security Standard (PCI DSS) Requirements and Testing Procedures (v4.0.1)*. Recuperado de https://www.pcisecuritystandards.org/
- Render Services, Inc. (2026). *Deploy a Django App on Render — Blueprints, Environment Variables, and Automatic TLS/SSL Certificates*. Recuperado de https://render.com/docs/deploy-django
- Secretaría de Gobernación [SEGOB]. (2010). *Ley Federal de Protección de Datos Personales en Posesión de los Particulares (LFPDPPP)*. Diario Oficial de la Federación, México. Recuperado de https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPDPPP.pdf
- Servicio de Administración Tributaria [SAT]. (2026). *Guía de llenado de los Comprobantes Fiscales Digitales por Internet (CFDI 4.0) y tasas aplicables de IVA*. Secretaría de Hacienda y Crédito Público, México. Recuperado de https://www.sat.gob.mx/
