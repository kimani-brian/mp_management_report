# -*- coding: utf-8 -*-
from odoo import fields, models


class ManagementReportLine(models.Model):
    _name = 'mp.management.report.line'
    _description = 'Management Report Line'
    _order = 'section, sequence, id'

    name = fields.Char(required=True, translate=True)
    section = fields.Selection(
        selection=[
            ('collections', 'Collections Analysis'),
            ('expenses', 'Expenses'),
        ],
        required=True,
        default='expenses',
        help='Section of the Management Report where this line is displayed.',
    )
    sequence = fields.Integer(default=10)
    account_codes = fields.Char(
        string='Account Codes',
        help='Comma separated list of account codes. Example: 510100,510200',
    )
    account_name_filter = fields.Char(
        string='Account Name Contains',
        help='Fallback used when none of the account codes are found. '
             'The first account whose name contains this text is used.',
    )
    account_ids = fields.Many2many(
        'account.account',
        'mp_mgmt_report_line_account_rel',
        'line_id',
        'account_id',
        string='Accounts',
        help='Optional explicit accounts. When set, the account codes are ignored.',
    )
    always_show = fields.Boolean(
        help='Show this line even when all monthly values are zero.',
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        help='Leave empty to make the line available to all companies.',
    )
    note = fields.Char()
    active = fields.Boolean(default=True)

    def _matches_company(self, company):
        self.ensure_one()
        return not self.company_id or self.company_id == company
