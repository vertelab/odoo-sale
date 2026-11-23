"""The templates themselves: ordinary projects marked as templates."""

from .common import ComposeCase


class TestTemplateData(ComposeCase):
    """A template is a project with is_template set — nothing else."""

    def test_templates_have_no_customer(self):
        """A template project is not attached to a customer."""
        template = self._make_template('Bas', [
            ('Read the order', 10),
            ('Enrich org number', 20),
        ])
        self.assertFalse(template.partner_id,
                         'a template has no customer')
        self.assertTrue(template.is_template)

    def test_three_templates_keep_their_sequence(self):
        """The agreed step list survives on the templates."""
        templates = [
            self._make_template('Bas', [('Read the order', 10), ('Enrich org number', 20)]),
            self._make_template('Workspace', [('DNS', 40), ('Third party', 50)]),
            self._make_template('Accounting', [
                ('Verify fiscal year', 30),
                ('Run the verification', 60),
            ]),
        ]
        for template in templates:
            self.assertFalse(template.partner_id)
            self.assertTrue(template.task_ids)
            for task in template.task_ids:
                self.assertTrue(task.sequence)

    def test_copy_from_template_keeps_five_steps(self):
        """A project created from a five-step template has five steps."""
        template = self._make_template('Bas', [
            ('Steg 1', 10),
            ('Steg 2', 20),
            ('Steg 3', 30),
            ('Steg 4', 40),
            ('Steg 5', 50),
        ])
        copy = template.copy({'name': 'Copy'})

        self.assertEqual(len(copy.task_ids), 5)
        self.assertFalse(copy.is_template,
                         'a copy is an ordinary project')
        self.assertEqual(
            copy.task_ids.sorted(lambda t: t.sequence).mapped('name'),
            ['Steg 1', 'Steg 2', 'Steg 3', 'Steg 4', 'Steg 5'],
            'step names are preserved on copy, not suffixed with (copy)',
        )
