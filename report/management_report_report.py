# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ManagementReportReport(models.AbstractModel):
    _name = 'report.mp_management_report.report_management'
    _description = 'Management Report PDF'

    @api.model
    def _get_report_values(self, docids, data=None):
        data = data or {}
        company = self.env['res.company'].browse(data.get('company_id')) or self.env.company
        year = data.get('year') or fields.Date.context_today(self).year
        show_zero = data.get('show_zero', False)
        report = self.env['mp.management.report'].get_report_data(
            year=year,
            company=company,
            show_zero=show_zero,
        )
        return {
            'doc_ids': docids,
            'doc_model': 'res.company',
            'docs': company,
            'report': report,
            'company': company,
            'generated_on': fields.Datetime.context_timestamp(
                self, fields.Datetime.now()
            ).strftime('%Y-%m-%d %H:%M'),
        }
