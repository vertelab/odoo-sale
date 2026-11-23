# -*- coding: utf-8 -*-
"""Tests for the sale coach (sale-coach).

Covers the three tools, the internal-note guarantee, the session context,
and the two rules the spec makes explicit: the coach changes no business
data, and the tool set has no writing business tool.

Run with `checkmodule -d <testdb> -m sale_ai -l test`.
"""

from odoo.tests.common import TransactionCase


class TestSaleCoachTools(TransactionCase):
    """The tools read, document, and change nothing else."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Coachkund AB'})
        cls.lead = cls.env['crm.lead'].create({
            'name': 'Coachaffär',
            'type': 'opportunity',
            'partner_id': cls.partner.id,
            'expected_revenue': 50000.0,
            'probability': 40.0,
            'description': 'Kunden vill ha en offert på SaaS.',
        })
        cls.product = cls.env['product.product'].create({
            'name': 'Coachtjänst',
            'type': 'service',
            'list_price': 2000.0,
        })
        cls.order = cls.env['sale.order'].create({
            'partner_id': cls.partner.id,
            'order_line': [(0, 0, {
                'product_id': cls.product.id,
                'product_uom_qty': 3,
                'price_unit': 2000.0,
            })],
        })

    # ── lead_get ───────────────────────────────────────────────────────

    def test_lead_get_returns_qualification_fields(self):
        """lead_get ger kund, etapp, sannolikhet och belopp."""
        res = self.env['sale.ai'].lead_get(self.lead.id)
        self.assertEqual(res['id'], self.lead.id)
        self.assertEqual(res['partner_id'], self.partner.id)
        self.assertEqual(res['partner_name'], 'Coachkund AB')
        self.assertEqual(res['probability'], 40.0)
        self.assertEqual(res['expected_revenue'], 50000.0)
        self.assertIn('SaaS', res['description'])

    def test_lead_get_missing_returns_error_naming_id(self):
        """Okänt id ger ett fel som namnger id:t — ingen tom struktur."""
        res = self.env['sale.ai'].lead_get(999999)
        self.assertIn('error', res)
        self.assertIn('999999', res['error'])
        self.assertNotIn('partner_id', res)

    # ── order_get ──────────────────────────────────────────────────────

    def test_order_get_returns_lines_and_amount(self):
        """order_get ger rader, belopp och valuta."""
        res = self.env['sale.ai'].order_get(self.order.id)
        self.assertEqual(res['id'], self.order.id)
        self.assertEqual(res['partner_id'], self.partner.id)
        self.assertEqual(res['line_count'], 1)
        self.assertEqual(len(res['lines']), 1)
        self.assertEqual(res['lines'][0]['quantity'], 3.0)
        self.assertIn('amount_total', res)
        self.assertIn('currency', res)

    def test_order_get_missing_returns_error(self):
        """Okänd offert ger ett fel."""
        res = self.env['sale.ai'].order_get(999999)
        self.assertIn('error', res)
        self.assertIn('999999', res['error'])

    # ── lead_add_note ──────────────────────────────────────────────────

    def test_lead_add_note_posts_internal_note(self):
        """Anteckningen är en INTERN notering — ingen mt_comment."""
        before = len(self.lead.message_ids)
        ok, msg = self.env['sale.ai'].lead_add_note(
            self.lead.id, 'Bedömning: Champion saknas.')
        self.assertTrue(ok, msg)
        self.assertGreater(len(self.lead.message_ids), before)
        note = self.lead.message_ids[0]
        self.assertEqual(note.message_type, 'comment')
        self.assertNotIn(
            'mail.mt_comment', note.subtype_id.get_external_id().values(),
            'anteckningen får inte notifiera kunden')

    def test_lead_add_note_empty_body_rejected(self):
        """Tom body avvisas och skapar ingen anteckning."""
        before = len(self.lead.message_ids)
        ok, msg = self.env['sale.ai'].lead_add_note(self.lead.id, '   ')
        self.assertFalse(ok)
        self.assertIn('body', msg.lower())
        self.assertEqual(len(self.lead.message_ids), before)

    def test_lead_add_note_missing_lead_rejected(self):
        """Okänd affär ger ett fel och skriver inget."""
        ok, msg = self.env['sale.ai'].lead_add_note(999999, 'x')
        self.assertFalse(ok)
        self.assertIn('999999', msg)

    # ── Session context ────────────────────────────────────────────────

    def test_lead_get_sets_session_context(self):
        """lead_get sätter lead_id + partner på sessionen."""
        session = self.env['ai.coworker.session'].create({
            'init_type': 'web_ui',
        })
        sale_ai = self.env['sale.ai'].with_context(
            _ai_context_model='ai.coworker.session',
            _ai_context_id=session.id)
        sale_ai.lead_get(self.lead.id)
        self.assertEqual(session.lead_id, self.lead)
        self.assertEqual(session.partner_id, self.partner)

    def test_order_get_sets_session_context(self):
        """order_get sätter order_id + partner på sessionen."""
        session = self.env['ai.coworker.session'].create({
            'init_type': 'web_ui',
        })
        sale_ai = self.env['sale.ai'].with_context(
            _ai_context_model='ai.coworker.session',
            _ai_context_id=session.id)
        sale_ai.order_get(self.order.id)
        self.assertEqual(session.order_id, self.order)
        self.assertEqual(session.partner_id, self.partner)

    def test_capture_without_session_is_noop(self):
        """Utan session i kontexten kastar capture-hooken inget."""
        session = self.env['sale.ai']._capture_session_from_lead(
            self.lead.id)
        self.assertFalse(session)

    def test_resolver_falls_back_to_lead(self):
        """sale_partner härleder kund ur affären när order saknas."""
        from odoo.addons.sale_ai.models.ai_coworker_session import (
            _sale_partner_strategy)
        session = self.env['ai.coworker.session'].create({
            'init_type': 'web_ui',
        })
        session.lead_id = self.lead
        session.partner_id = False
        _sale_partner_strategy(session)
        self.assertEqual(session.partner_id, self.partner)


class TestSaleCoachCoworker(TransactionCase):
    """The coworker's tool set and the no-business-write rule."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.coach = cls.env.ref('sale_ai.coworker_sale_coach')
        cls.analyst = cls.env.ref('sale_ai.agent_deal_analyst')

    def test_coworker_has_exactly_three_tools(self):
        """Coworkern har de tre verktygen — inga fler."""
        names = set(self.coach.tool_ids.mapped('name'))
        self.assertEqual(
            names, {'lead_get', 'order_get', 'lead_add_note'})

    def test_only_note_tool_writes(self):
        """Enda skrivande verktyget är anteckningen."""
        writing = self.coach.tool_ids.filtered(
            lambda t: t.risk_level not in ('safe', 'read_only'))
        self.assertEqual(writing.mapped('name'), ['lead_add_note'])

    def test_analyst_cannot_write(self):
        """Analytikern har inte anteckningsverktyget."""
        names = set(self.analyst.tool_ids.mapped('name'))
        self.assertNotIn('lead_add_note', names)
        self.assertIn('lead_get', names)
        self.assertIn('order_get', names)

    def test_coworker_has_four_skills(self):
        """Coworkern bär de fyra skillsen."""
        names = set(self.coach.skill_ids.mapped('name'))
        self.assertIn('Meddicc — kvalificering av en affär', names)
        self.assertIn('Challenger — utmana kundens antagande', names)
        self.assertIn('Affärsgranskning — nästa steg', names)
        self.assertIn('Kostnadskontext — kostnadsbärande arbete', names)

    def test_coach_session_leaves_probability_untouched(self):
        """En full coach-körning ändrar inte affärens sannolikhet."""
        partner = self.env['res.partner'].create({'name': 'Oförändrad AB'})
        lead = self.env['crm.lead'].create({
            'name': 'Oförändrad affär',
            'type': 'opportunity',
            'partner_id': partner.id,
            'probability': 35.0,
        })
        sale_ai = self.env['sale.ai']
        sale_ai.lead_get(lead.id)
        sale_ai.lead_add_note(lead.id, 'Bedömning: Economic buyer okänd.')
        self.assertEqual(lead.probability, 35.0)
