"""Shared fixtures for the sale_project_compose tests."""

from odoo.tests.common import TransactionCase


class ComposeCase(TransactionCase):
    """Base case: one customer, one product per template, template projects."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Testkund AB'})
        cls.stage_todo = cls.env['project.task.type'].create({
            'name': 'To Do',
            'sequence': 5,
        })

    @classmethod
    def _make_template(cls, name, steps):
        """Create a template project with `steps` as (name, sequence) pairs."""
        template = cls.env['project.project'].create({
            'name': name,
            'is_template': True,
            'type_ids': [(6, 0, cls.stage_todo.ids)],
        })
        cls.env['project.task'].create([
            {
                'name': step_name,
                'sequence': sequence,
                'project_id': template.id,
            }
            for step_name, sequence in steps
        ])
        return template

    @classmethod
    def _make_product(cls, name, templates):
        """Create a service product that generates a project from `templates`."""
        return cls.env['product.template'].create({
            'name': name,
            'type': 'service',
            'service_tracking': 'project_only',
            'invoice_policy': 'order',
            'list_price': 100.0,
            'project_template_ids': [(6, 0, [t.id for t in templates])],
        })

    def _make_order(self, products):
        """Create a quotation with one line per product."""
        return self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'order_line': [
                (0, 0, {
                    'product_id': product.product_variant_id.id,
                    'product_uom_qty': 1.0,
                    'price_unit': product.list_price,
                })
                for product in products
            ],
        })

    def _step_names(self, project):
        """Task names of the project, in sequence order."""
        return project.task_ids.sorted(
            lambda t: (t.sequence, t.id)
        ).mapped('name')
