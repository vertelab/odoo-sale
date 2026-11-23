from markupsafe import Markup
from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _action_confirm(self):
        """Confirm the order, then compose one project from the templates.

        `sale_project` runs first and creates one project per distinct
        template, linking each line to its own project. That leaves a customer
        buying three packages with three projects, each carrying only its own
        template's tasks.

        This override composes the union into the first project, deduplicates
        on task name and removes the now redundant projects. Orders whose
        lines carry no template, or only one, are left untouched.
        """
        res = super()._action_confirm()
        self._compose_project_from_templates()
        return res

    def _compose_project_from_templates(self):
        for order in self:
            template_projects = order.order_line._get_template_projects()
            if not template_projects:
                continue
            target = template_projects[0]
            order._merge_template_projects(target, template_projects - target)

    def _compose_template_tasks(self, project):
        """Copy the tasks of every template on this order into `project`.

        Returns the composed tasks and the `(name, sequence)` pairs that were
        copied, so the caller can report what happened.
        """
        self.ensure_one()
        composed = self.env['project.task']
        steps = []
        for line in self.order_line.filtered(
            lambda line: line.product_id.project_template_ids
        ):
            line_tasks, line_steps = line._compose_template_tasks(project)
            composed |= line_tasks
            steps += line_steps
        return composed, steps

    def _merge_template_projects(self, target, others):
        """Compose the templates into `target` and drop the redundant projects.

        `sale_project` created one project per template. Only the first one is
        kept; the tasks of all templates are copied into it from the templates
        themselves — not moved from the redundant projects — because a template
        can be shared by several products and its tasks must stay where they
        are.
        """
        self.ensure_one()
        composed, steps = self._compose_template_tasks(target)
        steps = self._dedup_steps(target, steps)

        if composed:
            composed.write({
                'partner_id': self.partner_id.id,
                'sale_order_id': self.id,
            })

        # Every line that pointed at a removed project now belongs to the target.
        self.order_line.filtered(
            lambda line: line.project_id in others
        ).write({'project_id': target.id})

        others.sudo().unlink()

        self._log_composed_steps(target, steps)

    def _dedup_steps(self, project, steps):
        """Drop the composed tasks that repeat a step name.

        The template tasks are copied one by one, so a step that appears in two
        templates exists twice in the new project. The name is the human
        identity of a step (design D4), so the first occurrence wins and the
        later copies are removed.

        Returns the surviving `(name, sequence)` pairs — but only when
        something was actually merged. An empty list means "nothing to
        report", which is what keeps a composition without overlap quiet in
        the chatter.
        """
        self.ensure_one()
        seen = set()
        unique = []
        for name, sequence in steps:
            if name in seen:
                continue
            seen.add(name)
            unique.append((name, sequence))
        if len(unique) == len(steps):
            return []

        Task = self.env['project.task'].sudo()
        keep = set()
        for task in Task.search(
            [('project_id', '=', project.id), ('name', 'in', list(seen))],
            order='sequence, id',
        ):
            if task.name in keep:
                task.unlink()
            else:
                keep.add(task.name)
        return unique

    def _log_composed_steps(self, project, steps):
        """Record the merged steps in the project chatter.

        The dedup happens silently otherwise: a step that existed in two
        templates shows up once, and nothing says why. The message is only
        posted when something was actually merged.
        """
        self.ensure_one()
        if not steps:
            return
        rows = Markup('').join(
            Markup(self.env._('<li>%(name)s (sequence %(sequence)s)</li>')) % {
                'name': name,
                'sequence': sequence,
            }
            for name, sequence in steps
        )
        body = Markup(
            self.env._('<p>Composed work steps from %s templates:</p><ul>%s</ul>')
        ) % (len({name for name, _seq in steps}), rows)
        project.sudo().message_post(
            body=body,
            message_type='notification',
            subtype_xmlid='mail.mt_note',
        )


class ProjectProject(models.Model):
    _inherit = 'project.project'

    def map_tasks(self, new_project_id):
        """Copy the template tasks with their names intact.

        `project.project.copy()` copies the tasks through `map_tasks`, which
        calls `project.task.copy_data`. Without `copy_project` in the context
        the copy is renamed "<name> (copy)" — for a template copy that is
        wrong: the step keeps its name, and the dedup contract in D4 is built
        on the name.
        """
        return super(
            ProjectProject, self.with_context(copy_project=True)
        ).map_tasks(new_project_id)
