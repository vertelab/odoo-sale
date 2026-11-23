"""Order confirmation: one project per order, linked to the customer."""

from .common import ComposeCase


class TestOrderConfirm(ComposeCase):
    """The confirmed order owns exactly one project."""

    def test_three_packages_give_one_project(self):
        """Three lines with three templates give exactly one project."""
        template_a = self._make_template('Bas', [('Read the order', 10)])
        template_b = self._make_template('Workspace', [('DNS', 40)])
        template_c = self._make_template('Accounting', [('Bokslut', 30)])
        order = self._make_order([
            self._make_product('Bas-paket', [template_a]),
            self._make_product('Workspace-paket', [template_b]),
            self._make_product('Accounting-paket', [template_c]),
        ])
        order.action_confirm()

        projects = order.order_line.mapped('project_id')
        self.assertEqual(len(projects), 1, 'the order must give exactly one project')
        self.assertEqual(order.project_id, projects)

    def test_project_customer_is_order_customer(self):
        """The composed project belongs to the order's customer."""
        template = self._make_template('Bas', [('Read the order', 10)])
        order = self._make_order([
            self._make_product('Bas-paket', [template]),
            self._make_product('Bas-paket 2', [template]),
        ])
        order.action_confirm()

        self.assertEqual(order.project_id.partner_id, self.partner)

    def test_composed_project_is_not_a_template(self):
        """The result of a composition is a real project, not a template."""
        template = self._make_template('Bas', [('Read the order', 10)])
        order = self._make_order([
            self._make_product('Bas-paket', [template]),
            self._make_product('Bas-paket 2', [template]),
        ])
        order.action_confirm()

        self.assertFalse(order.project_id.is_template)

    def test_template_projects_are_removed(self):
        """The redundant per-template projects do not linger."""
        template_a = self._make_template('Bas', [('Read the order', 10)])
        template_b = self._make_template('Workspace', [('DNS', 40)])
        order = self._make_order([
            self._make_product('Bas-paket', [template_a]),
            self._make_product('Workspace-paket', [template_b]),
        ])
        order.action_confirm()

        self.assertEqual(
            self.env['project.project'].search_count([
                ('id', 'in', order.project_id.ids),
            ]),
            1,
        )
        self.assertEqual(
            order.project_id.name,
            order.name,
            'the remaining project is the first one created',
        )

    def test_tasks_are_linked_to_the_order(self):
        """Composed tasks point at the sale order and the customer."""
        template_a = self._make_template('Bas', [('Read the order', 10)])
        template_b = self._make_template('Workspace', [('DNS', 40)])
        order = self._make_order([
            self._make_product('Bas-paket', [template_a]),
            self._make_product('Workspace-paket', [template_b]),
        ])
        order.action_confirm()

        for task in order.project_id.task_ids:
            self.assertEqual(task.partner_id, self.partner)
            self.assertEqual(task.sale_order_id, order)
