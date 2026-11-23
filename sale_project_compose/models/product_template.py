from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    project_template_ids = fields.Many2many(
        comodel_name='project.project',
        relation='product_template_project_template_rel',
        column1='product_template_id',
        column2='project_id',
        string='Project Templates',
        domain=[('is_template', '=', True)],
        help="Projects marked as templates whose tasks are composed into one "
             "project when an order containing this product is confirmed.",
    )
