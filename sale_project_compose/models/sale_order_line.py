from odoo import models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _get_template_projects(self):
        """Return the projects generated for these lines, one per template.

        `sale_project` has already created a project per distinct template and
        linked it through `project_id`. The projects are copies, so
        `is_template` is False on them — what identifies them as template
        projects is that the product carries templates at all.

        The order of the recordset follows the lines (`sequence`, `id`), which
        is the order in which `sale_project` created the projects. The first
        element is therefore the project that becomes the composed one.
        """
        template_lines = self.filtered(
            lambda line: line.product_id.project_template_ids
        )
        return template_lines.project_id

    def _compose_template_task_vals(self, project):
        """Prepare the values for one composed task.

        The task is copied from the template task, so everything that lives on
        the task (description, allocated hours, tags, stage) survives. Only the
        project, the customer and the sale order link are replaced.
        """
        self.ensure_one()
        vals = {
            'project_id': project.id,
            'partner_id': self.order_id.partner_id.id,
            'sale_order_id': self.order_id.id,
        }
        if not project.sale_line_id:
            vals['sale_line_id'] = self.id
        return vals

    def _compose_template_tasks(self, project):
        """Copy the tasks of every template this line carries into `project`.

        Returns the composed tasks and the list of `(name, sequence)` pairs the
        caller needs to report a dedup in the chatter.
        """
        self.ensure_one()
        Task = self.env['project.task'].sudo()
        composed = Task.browse()
        steps = []
        for template in self.product_id.project_template_ids:
            template_tasks = template.with_context(
                active_test=False
            ).task_ids.filtered(lambda t: not t.parent_id)
            for template_task in template_tasks.sorted(
                lambda t: (t.sequence, t.id)
            ):
                composed |= template_task.with_context(
                    copy_project=True,
                ).copy(self._compose_template_task_vals(project))
                steps.append((template_task.name, template_task.sequence))
        return composed, steps
