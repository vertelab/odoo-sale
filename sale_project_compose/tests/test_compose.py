"""Composition: union, dedup, order and idempotence."""

from .common import ComposeCase


class TestCompose(ComposeCase):
    """One project per order, composed from several templates."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Three templates with overlapping steps: "Read the order" is in A and B,
        # "Run the verification" is in A and C.
        cls.template_a = cls._make_template('Bas', [
            ('Read the order', 10),
            ('Enrich org number', 20),
            ('Run the verification', 60),
        ])
        cls.template_b = cls._make_template('Workspace', [
            ('Read the order', 10),
            ('DNS', 40),
            ('Third party', 50),
        ])
        cls.template_c = cls._make_template('Accounting', [
            ('Verify fiscal year', 30),
            ('Run the verification', 60),
        ])
        cls.product_a = cls._make_product('Bas-paket', [cls.template_a])
        cls.product_b = cls._make_product('Workspace-paket', [cls.template_b])
        cls.product_c = cls._make_product('Accounting-paket', [cls.template_c])

    def test_compose_templates_returns_union_without_duplicates(self):
        """Union of the three templates, each name exactly once."""
        order = self._make_order([self.product_a, self.product_b, self.product_c])
        order.action_confirm()

        names = self._step_names(order.project_id)
        self.assertEqual(
            sorted(names),
            sorted([
                'Read the order',
                'Enrich org number',
                'Verify fiscal year',
                'DNS',
                'Third party',
                'Run the verification',
            ]),
        )
        self.assertEqual(len(names), len(set(names)),
                         'no step may appear twice')

    def test_unique_steps_are_kept(self):
        """Steps that only exist in one template survive."""
        order = self._make_order([self.product_a, self.product_b])
        order.action_confirm()

        names = self._step_names(order.project_id)
        self.assertIn('Enrich org number', names)
        self.assertIn('DNS', names)
        self.assertIn('Third party', names)

    def test_steps_are_ordered_by_sequence(self):
        """The composed project follows sequence, not template order."""
        order = self._make_order([self.product_a, self.product_b, self.product_c])
        order.action_confirm()

        self.assertEqual(
            self._step_names(order.project_id),
            [
                'Read the order',        # 10
                'Enrich org number',     # 20
                'Verify fiscal year',    # 30
                'DNS',                   # 40
                'Third party',           # 50
                'Run the verification',  # 60
            ],
        )

    def test_line_order_does_not_matter(self):
        """Reversed line order gives the same step order."""
        natural = self._make_order(
            [self.product_a, self.product_b, self.product_c])
        natural.action_confirm()

        reversed_order = self._make_order(
            [self.product_c, self.product_b, self.product_a])
        reversed_order.action_confirm()

        self.assertEqual(
            self._step_names(natural.project_id),
            self._step_names(reversed_order.project_id),
        )

    def test_same_sequence_is_stable(self):
        """Two steps sharing a sequence keep a deterministic order."""
        first = self._make_template('Ett', [('Alfa', 10)])
        second = self._make_template('Tva', [('Beta', 10)])
        product_first = self._make_product('Ett-paket', [first])
        product_second = self._make_product('Tva-paket', [second])

        order_one = self._make_order([product_first, product_second])
        order_one.action_confirm()
        order_two = self._make_order([product_first, product_second])
        order_two.action_confirm()

        self.assertEqual(
            self._step_names(order_one.project_id),
            self._step_names(order_two.project_id),
        )

    def test_second_order_creates_new_project_and_leaves_first_alone(self):
        """A new purchase gives a new project; the first one is untouched."""
        first_order = self._make_order([self.product_a, self.product_b])
        first_order.action_confirm()
        first_project = first_order.project_id
        before = {
            'name': first_project.name,
            'partner_id': first_project.partner_id.id,
            'tasks': self._step_names(first_project),
        }

        second_order = self._make_order([self.product_c])
        second_order.action_confirm()

        self.assertNotEqual(second_order.project_id, first_project)
        self.assertEqual(first_project.name, before['name'])
        self.assertEqual(first_project.partner_id.id, before['partner_id'])
        self.assertEqual(self._step_names(first_project), before['tasks'])

    def test_dedup_is_logged_in_chatter(self):
        """A merge is reported in the project chatter."""
        order = self._make_order([self.product_a, self.product_b])
        order.action_confirm()

        messages = order.project_id.message_ids.filtered(
            lambda m: 'Composed work steps' in (m.body or '')
        )
        self.assertTrue(messages, 'the dedup must be visible in the chatter')
        self.assertIn('Read the order', messages[0].body)

    def test_no_chatter_message_without_overlap(self):
        """Two templates sharing no step merge nothing, and say nothing."""
        template_x = self._make_template('X', [('Unik X', 10)])
        template_y = self._make_template('Y', [('Unik Y', 20)])
        order = self._make_order([
            self._make_product('X-paket', [template_x]),
            self._make_product('Y-paket', [template_y]),
        ])
        order.action_confirm()

        messages = order.project_id.message_ids.filtered(
            lambda m: 'Composed work steps' in (m.body or '')
        )
        self.assertFalse(messages,
                         'no duplicate step, no dedup message')
