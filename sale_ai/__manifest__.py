# -*- coding: utf-8 -*-
{
    'name': 'Sale: AI Bridge',
    'version': '18.0.1.1.0',
    'summary': 'Sale coach, session context for sale.order + OKF indexing',
    'category': 'Sales',
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se',
    'license': 'AGPL-3',
    'description': """
        Bridge between sale.order and the AI core.

        CONTEXT: a session that works with a sale.order must know which
        order and which customer it works with — otherwise cost context,
        lineage and memory attach to nothing. The domain fields live here,
        not in ai_agent_core: the core stays domain-free, exactly as
        project_ai does it for project.task.

        OKF: a quotation is knowledge — what the customer ordered, at what
        price, under what terms. `sale.order` inherits ai.okf.indexable.mixin
        so it becomes an OKF concept in the company scope. The order LINES
        are not indexed separately: they are carried by the order summary.
        Twenty lines times ten thousand orders would be two hundred thousand
        concepts of noise.

        ACCESS: the concept is company knowledge, but access follows the
        order's read rights. A quotation a user may not read must not be
        injected.

        COACH: the `Säljcoach` coworker reads an opportunity (crm.lead) and
        a quotation (sale.order), assesses the deal against a qualification
        framework, proposes a conversational approach, and documents the
        assessment as an INTERNAL note. It changes no business data — the
        note is the only write path. The methodology lives in four skills in
        this module, not in the core.
    """,
    'depends': [
        'sale',
        'crm',
        'ai_agent_core',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/okf_artifact_types_sale.xml',
        'data/sale_tools.xml',
        'data/sale_skills.xml',
        'data/sale_agents.xml',
        'data/sale_coworkers.xml',
    ],
    'demo': [],
    'application': False,
    'installable': True,
    'auto_install': True,
}
