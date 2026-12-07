# -*- coding: utf-8 -*-
from datetime import datetime

from odoo import _, fields, http
from odoo.exceptions import AccessError
from odoo.http import request

from odoo.addons.mp_management_report.report.management_report_excel import generate_excel


class ManagementReportController(http.Controller):

    def _check_access(self):
        user = request.env.user
        if not (
            user.has_group('account.group_account_readonly')
            or user.has_group('account.group_account_invoice')
        ):
            raise AccessError(_('You are not allowed to access the Management Report.'))

    def _parse_year(self, year):
        try:
            return int(year)
        except (TypeError, ValueError):
            return fields.Date.context_today(request.env.user).year

    def _parse_show_zero(self, show_zero):
        return str(show_zero).lower() in ('1', 'true', 'yes', 'on')

    def _get_report(self, year, show_zero):
        company = request.env.company
        return request.env['mp.management.report'].get_report_data(
            year=year,
            company=company,
            show_zero=show_zero,
        )

    @http.route(['/management-report'], type='http', auth='user', methods=['GET'], csrf=False)
    def management_report_page(self, year=None, show_zero=None, **kwargs):
        self._check_access()
        year = self._parse_year(year)
        show_zero = self._parse_show_zero(show_zero)
        company = request.env.company
        report = self._get_report(year, show_zero)
        years = request.env['mp.management.report'].available_years(company)
        if year not in years:
            years.append(year)
            years = sorted(set(years))
        return request.render('mp_management_report.report_page', {
            'report': report,
            'company': company,
            'years': years,
            'show_zero': show_zero,
            'created_on': fields.Date.context_today(request.env.user).strftime('%b %-d, %Y'),
        })

    @http.route(['/management-report/excel'], type='http', auth='user', methods=['GET'], csrf=False)
    def management_report_excel(self, year=None, show_zero=None, **kwargs):
        self._check_access()
        year = self._parse_year(year)
        show_zero = self._parse_show_zero(show_zero)
        report = self._get_report(year, show_zero)
        content = generate_excel(report)
        filename = 'Management_Report_%s_%s.xlsx' % (
            report['year'],
            datetime.now().strftime('%Y%m%d_%H%M%S'),
        )
        return request.make_response(
            content,
            headers=[
                ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
                ('Content-Disposition', 'attachment; filename="%s"' % filename),
                ('Content-Length', str(len(content))),
                ('Cache-Control', 'no-store'),
            ],
        )

    @http.route(['/management-report/pdf'], type='http', auth='user', methods=['GET'], csrf=False)
    def management_report_pdf(self, year=None, show_zero=None, **kwargs):
        self._check_access()
        year = self._parse_year(year)
        show_zero = self._parse_show_zero(show_zero)
        company = request.env.company
        content, _report_type = request.env['ir.actions.report']._render_qweb_pdf(
            'mp_management_report.action_report_management',
            res_ids=[company.id],
            data={
                'year': year,
                'company_id': company.id,
                'show_zero': show_zero,
            },
        )
        filename = 'Management_Report_%s_%s.pdf' % (
            year,
            datetime.now().strftime('%Y%m%d_%H%M%S'),
        )
        return request.make_response(
            content,
            headers=[
                ('Content-Type', 'application/pdf'),
                ('Content-Disposition', 'attachment; filename="%s"' % filename),
                ('Content-Length', str(len(content))),
                ('Cache-Control', 'no-store'),
            ],
        )
