"""Product ↔ template link: domain, view and the untouched no-template flow."""

from .common import ComposeCase


class TestProductTemplates(ComposeCase):
    """The product carries templates; the field is the only new input."""

    def test_domain_only_accepts_templates(self):
        """A normal project must not be selectable as a template."""
        field = self.env['product.template']._fields['project_template_ids']
        self.assertIn(('is_template', '=', True), field.domain,
                      'the field must filter on is_template')

    def test_composition_uses_only_marked_projects(self):
        """A project that is not marked as a template contributes no steps."""
        template = self._make_template('Bas', [('Read the order', 10)])
        plain = self.env['project.project'].create({'name': 'Vanligt projekt'})
        self.env['project.task'].create({
            'name': 'Ska inte kopieras',
            'project_id': plain.id,
        })
        product = self._make_product('Bas-paket', [template])
        order = self._make_order([product])
        order.action_confirm()

        names = self._step_names(order.project_id)
        self.assertEqual(names, ['Read the order'])
        self.assertNotIn('Ska inte kopieras', names,
                         'a project without is_template contributes nothing')

    def test_product_without_template_is_untouched(self):
        """A product without templates behaves exactly as before the module."""
        product = self.env['product.template'].create({
            'name': 'Service without template',
            'type': 'service',
            'service_tracking': 'project_only',
            'invoice_policy': 'order',
            'list_price': 100.0,
        })
        order = self._make_order([product])
        order.action_confirm()

        self.assertEqual(len(order.project_id), 1,
                         'sale_project creates a project as usual')
        self.assertFalse(order.project_id.is_template)
        self.assertEqual(order.project_id.partner_id, self.partner)
        self.assertFalse(order.project_id.task_ids,
                         'the module adds no steps')
