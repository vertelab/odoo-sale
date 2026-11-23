# -*- coding: utf-8 -*-
"""sale.ai — business logic for the sale coach's tools.

`sale-coach`: the coach reads an opportunity, reads a quotation, and
documents its assessment in the chatter. That is the whole write surface —
the coach never changes business data (probability, stage, amounts, lines).

The pattern is `helpdesk_ai/models/helpdesk_ai.py`: the `ai.tool` records
are thin shells that call methods here. Keeping the logic in a model makes
it testable without an LLM and readable without XML.

Every method calls `_capture_session_from_*` so the session gets domain
context — the same path `helpdesk_ai` uses, via
`env.context['_ai_context_model']`/`['_ai_context_id']`.
"""

import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class SaleAI(models.AbstractModel):
    _name = 'sale.ai'
    _description = 'Sale AI — business logic for the sale coach tools'

    # ── Context ────────────────────────────────────────────────────────

    @api.model
    def _current_session(self):
        """Return the session in the env context, or an empty recordset.

        The session is set by the openai_api path. A hook must never raise,
        so an absent session is a silent no-op.
        """
        if self.env.context.get('_ai_context_model') != \
                'ai.coworker.session':
            return self.env['ai.coworker.session']
        sess = self.env['ai.coworker.session'].browse(
            int(self.env.context.get('_ai_context_id') or 0))
        return sess if sess.exists() else self.env['ai.coworker.session']

    @api.model
    def _capture_session_from_lead(self, lead_id):
        """Tag the current session with opportunity/customer context."""
        try:
            sess = self._current_session()
            if sess:
                sess._capture_context(lead=lead_id)
            return sess
        except Exception as e:
            _logger.warning('session capture from lead failed: %s', e)
            return self.env['ai.coworker.session']

    @api.model
    def _capture_session_from_order(self, order_id):
        """Tag the current session with order/customer context."""
        try:
            sess = self._current_session()
            if sess:
                sess._capture_context(order=order_id)
            return sess
        except Exception as e:
            _logger.warning('session capture from order failed: %s', e)
            return self.env['ai.coworker.session']

    # ── Reading ────────────────────────────────────────────────────────

    @api.model
    def lead_get(self, lead_id):
        """Return opportunity info (dict) for a crm.lead.

        The fields are the ones the qualification needs: who the customer
        is, where the deal sits, how much it is worth, when it is expected,
        and what the salesperson has written down. No field is invented —
        the coach may only cite what is actually here.
        """
        lead = self.env['crm.lead'].sudo().browse(int(lead_id))
        if not lead.exists():
            return {'error': 'Opportunity %s not found' % lead_id}
        self._capture_session_from_lead(lead.id)
        return {
            'id': lead.id,
            'name': lead.name,
            'type': lead.type,
            'partner_id': lead.partner_id.id if lead.partner_id else None,
            'partner_name': lead.partner_id.name if lead.partner_id
                            else (lead.partner_name or ''),
            'stage': lead.stage_id.name if lead.stage_id else '',
            'probability': lead.probability,
            'expected_revenue': lead.expected_revenue,
            'currency': lead.currency_id.name if lead.currency_id else '',
            'date_deadline': lead.date_deadline.isoformat()
                             if lead.date_deadline else None,
            'user_id': lead.user_id.id if lead.user_id else None,
            'user_name': lead.user_id.name if lead.user_id else '',
            'team': lead.team_id.name if lead.team_id else '',
            'description': (lead.description or '')[:2000],
            'create_date': lead.create_date.isoformat()
                           if lead.create_date else None,
        }

    @api.model
    def order_get(self, order_id):
        """Return quotation info (dict) for a sale.order.

        The coach reads a quotation to review it before it goes out: what
        is on it, what it costs, on what terms. The lines are summarised,
        not listed one by one — the summary is what a reviewer needs.

        `opportunity_id` is included only when `sale_crm` is installed; the
        field does not exist without it.
        """
        order = self.env['sale.order'].sudo().browse(int(order_id))
        if not order.exists():
            return {'error': 'Quotation %s not found' % order_id}
        self._capture_session_from_order(order.id)
        lines = []
        for line in order.order_line:
            lines.append({
                'product': line.product_id.display_name
                           if line.product_id else line.name,
                'quantity': line.product_uom_qty,
                'price_unit': line.price_unit,
                'subtotal': line.price_subtotal,
            })
        res = {
            'id': order.id,
            'name': order.name,
            'partner_id': order.partner_id.id if order.partner_id else None,
            'partner_name': order.partner_id.name if order.partner_id else '',
            'state': order.state,
            'amount_untaxed': order.amount_untaxed,
            'amount_tax': order.amount_tax,
            'amount_total': order.amount_total,
            'currency': order.currency_id.name if order.currency_id else '',
            'payment_term': order.payment_term_id.name
                            if order.payment_term_id else '',
            'date_order': order.date_order.isoformat()
                          if order.date_order else None,
            'validity_date': order.validity_date.isoformat()
                             if order.validity_date else None,
            'client_order_ref': order.client_order_ref or '',
            'note': (order.note or '')[:1000],
            'line_count': len(order.order_line),
            'lines': lines,
        }
        if 'opportunity_id' in order._fields:
            res['opportunity_id'] = (order.opportunity_id.id
                                     if order.opportunity_id else None)
        return res

    # ── Writing — the only write path ──────────────────────────────────

    @api.model
    def lead_add_note(self, lead_id, body):
        """Post an INTERNAL note on the opportunity's chatter.

        `message_type='comment'` WITHOUT `subtype_xmlid='mail.mt_comment'`
        is Odoo's internal note: it does not notify the customer. That is
        deliberate and is the difference from
        `helpdesk_ai.ticket_post_answer` — a customer must never read "this
        deal has no champion".

        This is the coach's only write path. It writes no business field.
        """
        lead = self.env['crm.lead'].sudo().browse(int(lead_id))
        if not lead.exists():
            return False, 'Opportunity %s not found' % lead_id
        if not body or not str(body).strip():
            return False, 'Missing note body'
        lead.message_post(body=str(body), message_type='comment')
        self._capture_session_from_lead(lead.id)
        return True, 'Note posted on %s' % (lead.name or lead.id)
