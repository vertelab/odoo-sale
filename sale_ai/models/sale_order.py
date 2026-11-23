# -*- coding: utf-8 -*-
"""sale.order — OKF indexable (sale_ai).

`sale-ai-bridge`: a quotation IS knowledge — what the customer ordered, at
what price, under what terms. But it is invisible to memory without this
bridge.

SCOPE: `company` — a quotation is the company's knowledge, not the
salesperson's. Access follows the order's read rights (via
`_resolve_visible_sources` in the core).

LINES: `sale.order.line` is NOT indexed separately. The lines are carried
by the order summary. Twenty lines times ten thousand orders = two hundred
thousand concepts of noise.

CONTRACT (verified against ai_okf_mixin.py 2026-11-19):
  `_okf_concept_key(lang=None, owner_id=None)` — default `<model>,<id>`
  `_okf_owner_vals()` — exactly ONE owner
  `_okf_summary_source(owner_vals=None)` — the summary
  `_okf_dirty_fields()` — fields whose change makes the OKF fields stale
  `_okf_artifact_type()` — the bridge's own type
  `_okf_skip_reason()` — None = index

The model owns its SOURCES; `ai.okf.mixin` owns the fields and the flag.
"""

from odoo import models, fields


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'ai.okf.mixin']

    # OKF tags: own relation table (a many2many cannot live on an abstract
    # mixin — it would give the same table to every inheriting model).
    okf_tags = fields.Many2many(
        'ai.okf.tag', 'sale_order_okf_tag_rel', 'res_id', 'tag_id',
        string='OKF Tags')

    # ── Sources ────────────────────────────────────────────────────────
    #
    # `okf_body`  generic: `name` + `client_order_ref` + `note`
    # `okf_tags`  own relation table above
    # `okf_links` generic: `partner_id` (res.partner carries the mixin via
    #             base_ai), `company_id`

    def _okf_artifact_type(self):
        """The bridge's own type (okf-mixin D12)."""
        return 'sale_order'

    def _okf_summary_source(self, owner_vals=None):
        """Customer, status, amount, currency, date and line summary.

        Deterministic and free — no LLM is needed to know that a quotation
        is summarised by customer, amount and lines.
        """
        self.ensure_one()
        parts = []
        if self.partner_id:
            parts.append(self.partner_id.display_name)
        if self.state:
            selection = dict(self._fields['state'].selection)
            parts.append(selection.get(self.state, self.state))
        if self.amount_total:
            currency = self.currency_id.name or ''
            parts.append('%s %s' % (self.amount_total, currency))
        if self.date_order:
            parts.append(str(self.date_order)[:10])
        if self.order_line:
            kinds = {}
            for line in self.order_line:
                key = line.product_id.type if line.product_id else 'other'
                kinds[key] = kinds.get(key, 0) + 1
            parts.append('%d lines (%s)' % (
                len(self.order_line),
                ', '.join('%d x %s' % (n, k) for k, n in kinds.items())))
        return ' — '.join(parts) if parts else None

    def _okf_dirty_fields(self):
        """Fields whose change makes the OKF fields stale.

        state/amount_total/partner_id change the summary. Internal notes
        say nothing about the knowledge and must not flag.
        """
        return {'state', 'amount_total', 'partner_id', 'currency_id',
                'date_order', 'order_line', 'active'}

    def _okf_skip_reason(self):
        """A cancelled order is "empty right now", not "empty forever".

        The concept is archived via retention, not by skipping it here.
        """
        return None

    # ── Registration (okf-mixin D11) ───────────────────────────────────

    def _register_hook(self):
        """Register the model for dirty indexing.

        Registration, not overriding: `_okf_indexable_models()` is an
        `@api.model` on an abstract model.
        """
        res = super()._register_hook()
        self.env['ai.okf.mixin']._okf_register_indexable('sale.order')
        return res
