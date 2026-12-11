
from odoo import models, fields, api


class PosOrder(models.Model):
    _inherit = 'pos.order'

    vendedora_id = fields.Many2one(
        'joyeria.vendedora',
        string='Vendedora'
    )

    @api.model
    def _order_fields(self, ui_order):
        result = super()._order_fields(ui_order)
        result['vendedora_id'] = ui_order.get('vendedora_id')
        return result

    def export_for_ui(self):
        result = super().export_for_ui()

        for order in result:
            pos_order = self.browse(order['id'])
            order['vendedora_name'] = (
                pos_order.vendedora_id.name
                if pos_order.vendedora_id else ""
            )

        return result

    # ==========================================
    # EXPORTACIÓN: SUMA TOTAL DE DEPÓSITOS
    # ==========================================

    def export_data(self, fields_to_export):
        result = super().export_data(fields_to_export)

        # Buscar la columna Total Depósito
        if 'total_deposito' in fields_to_export:

            # Calcular la suma de las órdenes seleccionadas
            suma_total_deposito = sum(
                self.mapped('total_deposito')
            )

            # Crear una fila final
            fila_total = [False] * len(fields_to_export)

            # Ubicación de la columna Total Depósito
            indice_deposito = fields_to_export.index(
                'total_deposito'
            )

            # Agregar etiqueta si existe otra columna
            if indice_deposito != 0:
                fila_total[0] = "TOTAL SELECCIONADO"

            # Agregar la suma en la columna correspondiente
            fila_total[indice_deposito] = suma_total_deposito

            # Añadir la fila al final del Excel
            result['datas'].append(fila_total)

        return result

    # ==========================================
    # CAMPOS PARA EXPORTAR MÉTODOS DE PAGO
    # ==========================================

    total_efectivo = fields.Float(
        string="Total Efectivo",
        compute="_compute_totales_pago",
        store=True
    )

    total_banco = fields.Float(
        string="Total Banco",
        compute="_compute_totales_pago",
        store=True
    )

    total_cuenta_cliente = fields.Float(
        string="Total Cuenta de Cliente",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_neto_efectivo = fields.Float(
        string="Total Venta Neto Efectivo",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_neto_transferencia = fields.Float(
        string="Total Venta Neto Transferencia",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_neto_credito = fields.Float(
        string="Total Venta Neto Tarjeta de Crédito",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_efectivo = fields.Float(
        string="Total Venta Efectivo",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_credito = fields.Float(
        string="Total Venta Tarjeta Credito",
        compute="_compute_totales_pago",
        store=True
    )

    total_venta_transferencia = fields.Float(
        string="Total Venta Transferencia",
        compute="_compute_totales_pago",
        store=True
    )

    total_gasto = fields.Float(
        string="Total Gasto",
        compute="_compute_totales_pago",
        store=True
    )

    # ==========================================
    # CAMPO TOTAL DEPÓSITO
    # ==========================================

    total_deposito = fields.Float(
        string="Total Depósito",
        compute="_compute_totales_pago",
        store=True
    )

    # ==========================================
    # CÁLCULO DE MÉTODOS DE PAGO Y GASTOS
    # ==========================================

    @api.depends(
        'payment_ids.amount',
        'payment_ids.payment_method_id',
        'lines.es_producto_gasto',
        'lines.precio_bloqueado'
    )
    def _compute_totales_pago(self):

        for order in self:

            efectivo = 0
            banco = 0
            cuenta_cliente = 0
            venta_neto_efectivo = 0
            venta_neto_transferencia = 0
            venta_neto_credito = 0
            venta_efectivo = 0
            venta_credito = 0
            venta_transferencia = 0
            gasto = 0

            for payment in order.payment_ids:

                metodo = payment.payment_method_id.name

                if metodo == "Efectivo":
                    efectivo += payment.amount

                elif metodo == "Banco":
                    banco += payment.amount

                elif metodo == "Cuenta de cliente":
                    cuenta_cliente += payment.amount

                elif metodo == "Venta Neto Efectivo":
                    venta_neto_efectivo += payment.amount

                elif metodo == "Venta Neto Transferencia":
                    venta_neto_transferencia += payment.amount

                elif metodo == "Venta Neto Tarjeta de Crédito":
                    venta_neto_credito += payment.amount

                elif metodo == "Venta Efectivo":
                    venta_efectivo += payment.amount

                elif metodo == "Venta Tarjeta Credito":
                    venta_credito += payment.amount

                elif metodo == "Venta Transferencia":
                    venta_transferencia += payment.amount

            # ==========================================
            # CALCULAR TOTAL GASTOS
            # ==========================================

            gasto = sum(
                abs(line.precio_bloqueado or 0.0)
                for line in order.lines
                if line.es_producto_gasto
            )

            # ==========================================
            # GUARDAR TOTALES DE MÉTODOS DE PAGO
            # ==========================================

            order.total_efectivo = efectivo
            order.total_banco = banco
            order.total_cuenta_cliente = cuenta_cliente
            order.total_venta_neto_efectivo = venta_neto_efectivo
            order.total_venta_neto_transferencia = venta_neto_transferencia
            order.total_venta_neto_credito = venta_neto_credito
            order.total_venta_efectivo = venta_efectivo
            order.total_venta_credito = venta_credito
            order.total_venta_transferencia = venta_transferencia
            order.total_gasto = gasto

            # ==========================================
            # CALCULAR TOTAL DEPÓSITO
            # ==========================================

            order.total_deposito = (
                venta_efectivo
                + venta_neto_efectivo
                - gasto
            )

    # ==========================================
    # LÓGICA RMA Y NUEVO ABONO
    # ==========================================

    @api.model
    def create_from_ui(self, orders, draft=False):
        result = super().create_from_ui(orders, draft=draft)

        Reparacion = self.env['joyeria.reparacion']

        for order_data in orders:
            data = order_data.get('data', {})
            pos_reference = data.get('name')

            pos_order = self.search(
                [('pos_reference', '=', pos_reference)],
                limit=1
            )

            if not pos_order:
                continue

            for line in pos_order.lines:

                # ==========================================
                # PRODUCTO NUEVO ABONO
                # ==========================================

                if line.tipo_linea_rma == 'nuevo_abono':

                    if not line.numero_rma:
                        continue

                    reparacion = Reparacion.search([
                        ('name', '=', line.numero_rma)
                    ], limit=1)

                    if not reparacion:
                        continue

                    monto_abono = float(
                        line.price_subtotal_incl or 0.0
                    )

                    if monto_abono <= 0:
                        continue

                    # Acumular el nuevo abono al abono anterior
                    nuevo_abono = (
                        float(reparacion.abono or 0.0)
                        + monto_abono
                    )

                    reparacion.write({
                        'abono': nuevo_abono,
                    })

                    continue

                # ==========================================
                # LÓGICA ORIGINAL PRODUCTO RMA
                # ==========================================

                if not line.es_linea_rma_principal:
                    continue

                if not line.numero_rma:
                    continue

                reparacion = Reparacion.search([
                    ('name', '=', line.numero_rma)
                ], limit=1)

                if not reparacion:
                    continue

                saldo_pagado = float(line.saldo_rma or 0.0)

                if saldo_pagado <= 0:
                    continue

                nuevo_abono = (
                    float(reparacion.abono or 0.0)
                    + saldo_pagado
                )

                reparacion.write({
                    'abono': nuevo_abono,
                })

        return result
