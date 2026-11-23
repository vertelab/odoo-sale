# -*- coding: utf-8 -*-
"""Session context on ai.coworker.session — sale domain fields.

`sale-ai-bridge`: `order_id` is added by inheritance in the bridge (the
core stays domain-free). `partner_id`/`pi_session_id`/
`cost_context_confirmed` live in ai_agent_core (res.partner is a base
model).

Also registers the `sale_partner` resolver strategy in the core registry,
so coworkers with `cost_context_partner_strategy = "sale_partner"` get the
partner derived via order → customer.

`sale-coach`: `lead_id` is the coach's context — a session that works with
a crm.lead must know which opportunity it is coaching.

The pattern is project_ai's (`project_ai/models/ai_coworker_session.py`) —
same hooks, same independence, same "most recently worked context wins".
"""

import logging
import re

from odoo import fields, models

_logger = logging.getLogger(__name__)


def _sale_partner_strategy(session):
    """Resolver: find res.partner via order → customer, else lead → customer.

    No guessing: without an order or a lead no partner is set. An invented
    customer in the cost context is worse than no customer.
    """
    if session.order_id and session.order_id.partner_id:
        session.partner_id = session.order_id.partner_id.id
    elif session.lead_id and session.lead_id.partner_id:
        session.partner_id = session.lead_id.partner_id.id


try:
    from odoo.addons.ai_agent_core.models.ai_session import (
        register_cost_context_strategy)
    register_cost_context_strategy('sale_partner', _sale_partner_strategy)
except Exception as e:  # pragma: no cover — module load order
    _logger.warning('could not register the sale_partner strategy: %s', e)


class AICoworkerSessionSale(models.Model):
    _inherit = 'ai.coworker.session'

    order_id = fields.Many2one(
        'sale.order', string='Quotation/Order', index=True,
        ondelete='set null',
        help='Order (sale.order) the session works with. The customer is '
             'derived from the order.')

    lead_id = fields.Many2one(
        'crm.lead', string='Opportunity', index=True,
        ondelete='set null',
        help='Opportunity (crm.lead) the session coaches. The customer is '
             'derived from the opportunity when no order is set.')

    def _capture_context(self, order=None, lead=None, partner=None,
                         object_ref=None, **kwargs):
        """Single write point for the sale cost context.

        Derivation: order_id ← order; lead_id ← lead;
        partner_id ← order.partner_id (or lead.partner_id). Existing values
        are kept when nothing new is given ("most recently worked context
        wins" — no resets).

        Calls super() so other bridges (project_ai, prd_ai) join the MRO
        chain.
        """
        self.ensure_one()
        vals = {}
        if order:
            o = order if isinstance(order, models.BaseModel) else \
                self.env['sale.order'].browse(int(order))
            if o:
                vals['order_id'] = o.id
                # "Most recently worked context wins" — but a partner that
                # is already set is kept. Overwriting it would lose a
                # customer already confirmed for the session.
                if o.partner_id and not self.partner_id:
                    vals['partner_id'] = o.partner_id.id
        if lead:
            l = lead if isinstance(lead, models.BaseModel) else \
                self.env['crm.lead'].browse(int(lead))
            if l:
                vals['lead_id'] = l.id
                if l.partner_id and not self.partner_id:
                    vals['partner_id'] = l.partner_id.id
        if partner:
            par = partner if isinstance(partner, models.BaseModel) else \
                self.env['res.partner'].browse(int(partner))
            if par:
                vals['partner_id'] = par.id
        if vals:
            self.write(vals)
        return super()._capture_context(object_ref=object_ref)

    def _session_capture_context(self):
        """Core hook: derive the partner via the resolver strategy (sale_ai).

        Self-contained (calls the strategy directly) so it works even when
        the coworker's `cost_context_partner_strategy` is not set yet.
        """
        self.ensure_one()
        try:
            _sale_partner_strategy(self)
        except Exception as e:
            _logger.warning('session capture (sale) failed: %s', e)
        return super()._session_capture_context()

    def _session_auto_capture(self, prompt):
        """Deterministic context capture from the user's prompt.

        - `SO<number>` / `S0<number>` (Odoo order names) → order by `name`
        - `offert <id>` / `order <id>` / `#<id>` → order by numeric id

        Only captures when no order is set ("most recently worked context
        wins"). Silent no-op on error — hooks must never raise. Calls
        super() so other bridges capture too.
        """
        self.ensure_one()
        try:
            text = (prompt or '').strip()
            if not text:
                return super()._session_auto_capture(prompt)
            if not self.order_id:
                # Odoo order names: S00042 / SO42
                m = re.search(r'\bS[O0]\s*(\d{2,})\b', text, re.I)
                if m:
                    o = self.env['sale.order'].search(
                        [('name', '=ilike', 'S%' + m.group(1))], limit=1)
                    if not o:
                        o = self.env['sale.order'].search(
                            [('name', '=ilike', 'SO' + m.group(1))], limit=1)
                    if o.exists():
                        self._capture_context(order=o)
                        return super()._session_auto_capture(prompt)
                # Numeric id: "offert 42" / "order #42"
                m = re.search(
                    r'(?:offert|order)\s*#?\s*(\d{2,})', text, re.I)
                if m:
                    o = self.env['sale.order'].browse(int(m.group(1)))
                    if o.exists():
                        self._capture_context(order=o)
                        return super()._session_auto_capture(prompt)
        except Exception as e:
            _logger.warning('session auto-capture (sale) failed: %s', e)
        return super()._session_auto_capture(prompt)
