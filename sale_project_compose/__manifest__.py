{
    'name': 'Sale: Project Compose',
    'version': '18.0.1.0.0',
    'summary': 'Several project templates on a product give one onboarding project per order',
    'category': 'Sales',
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se',
    'license': 'AGPL-3',
    'description': """
        Compose one project from several project templates.

        `sale_project` creates one project per sale order line when the
        product uses `service_tracking = 'project_only'` or
        `'task_in_project'`. A customer buying three packages (bas +
        workspace + accounting) therefore gets three projects with scattered
        tasks instead of one onboarding project.

        `project_template` (OCA/project) gives the `is_template` flag and
        copies ONE project. This module lets a product carry several
        templates and copies the UNION of their tasks into ONE project per
        order, deduplicated on task name and ordered by `sequence` — never
        by order line order.

        A product without any template behaves exactly as before: the
        module does not touch that flow.
    """,
    'depends': [
        'sale_project',
        'project_template',
    ],
    'data': [
        'views/product_views.xml',
    ],
    'demo': [],
    'application': False,
    'installable': True,
    'auto_install': False,
}
