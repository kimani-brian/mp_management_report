# -*- coding: utf-8 -*-
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

MONTHS = [
    (1, 'January', 'Jan'),
    (2, 'February', 'Feb'),
    (3, 'March', 'Mar'),
    (4, 'April', 'Apr'),
    (5, 'May', 'May'),
    (6, 'June', 'Jun'),
    (7, 'July', 'Jul'),
    (8, 'August', 'Aug'),
    (9, 'September', 'Sep'),
    (10, 'October', 'Oct'),
    (11, 'November', 'Nov'),
    (12, 'December', 'Dec'),
]

EXPENSE_TYPES = ('expense', 'expense_direct_cost', 'expense_depreciation')
INCOME_TYPES = ('income', 'income_other')


class ManagementReport(models.AbstractModel):
    _name = 'mp.management.report'
    _description = 'Management Report Generator'

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @api.model
    def available_years(self, company=None):
        company = company or self.env.company
        self.env.cr.execute(
            """
            SELECT DISTINCT EXTRACT(YEAR FROM am.date)::int AS year
            FROM account_move am
            WHERE am.state = 'posted'
              AND am.company_id = %s
            ORDER BY year
            """,
            (company.id,),
        )
        years = [row[0] for row in self.env.cr.fetchall() if row[0]]
        current_year = fields.Date.context_today(self).year
        years.append(current_year)
        return sorted(set(years))

    @api.model
    def get_report_data(self, year=None, company=None, show_zero=False):
        company = company or self.env.company
        try:
            year = int(year)
        except (TypeError, ValueError):
            year = fields.Date.context_today(self).year

        start = date(year, 1, 1)
        end = date(year + 1, 1, 1)

        accounts = self.env['account.account'].with_company(company).search([
            ('company_ids', 'in', company.id),
        ])
        income_accounts = accounts.filtered(lambda a: a.account_type in INCOME_TYPES)
        expense_accounts = accounts.filtered(lambda a: a.account_type in EXPENSE_TYPES)
        cash_accounts = accounts.filtered(lambda a: a.account_type == 'asset_cash')

        account_month, movements = self._get_account_month_data(company, start, end)
        cash_month = self._get_collections_by_account(company, start, end, cash_accounts)

        sales_section = self._build_sales_section(movements, income_accounts)
        collections_section = self._build_collections_section(
            company, year, start, end, accounts, cash_accounts, cash_month, show_zero
        )
        expenses_section = self._build_expenses_section(
            company, accounts, expense_accounts, account_month, show_zero
        )

        total_expenses = expenses_section['total_line']['values']
        total_collections = collections_section['total_line']['values']
        net_sales = sales_section['net_line']['values']

        summary = [
            self._make_line(
                'Gross Income (Net Sales - Expenses)',
                [net_sales[i] - total_expenses[i] for i in range(12)],
                kind='gross',
                key='gross_income',
            ),
            self._make_line(
                'Net Cash Position (Collections - Expenses)',
                [total_collections[i] - total_expenses[i] for i in range(12)],
                kind='cash',
                key='net_cash_position',
            ),
        ]

        return {
            'year': year,
            'company': company,
            'company_name': company.name,
            'address_lines': self._get_address_lines(company),
            'title': 'MANAGEMENT REPORT %s' % year,
            'period_label': '%s - %s %s' % (
                MONTHS[0][1].upper(),
                MONTHS[-1][1].upper(),
                year,
            ),
            'year_total_label': '%s TOTAL' % year,
            'months': [
                {
                    'number': number,
                    'name': name.upper(),
                    'short': short,
                    'label': '%s %s' % (short, year),
                }
                for number, name, short in MONTHS
            ],
            'sales': sales_section,
            'collections': collections_section,
            'expenses': expenses_section,
            'sections': [sales_section, collections_section, expenses_section],
            'summary': summary,
            'totals': {
                'sales': sales_section['net_line']['total'],
                'credit_notes': sales_section['credit_line']['total'],
                'collections': collections_section['total_line']['total'],
                'expenses': expenses_section['total_line']['total'],
                'gross_income': sum(net_sales) - sum(total_expenses),
                'net_cash_position': sum(total_collections) - sum(total_expenses),
            },
        }

    # ------------------------------------------------------------------
    # Data extraction
    # ------------------------------------------------------------------
    def _get_account_month_data(self, company, start, end):
        """Return monthly debit/credit/balance per account and move type."""
        self.env.cr.execute(
            """
            SELECT aml.account_id,
                   EXTRACT(MONTH FROM aml.date)::int AS month,
                   am.move_type,
                   SUM(aml.debit) AS debit,
                   SUM(aml.credit) AS credit,
                   SUM(aml.balance) AS balance
            FROM account_move_line aml
            JOIN account_move am ON am.id = aml.move_id
            WHERE am.state = 'posted'
              AND am.company_id = %s
              AND aml.date >= %s
              AND aml.date < %s
            GROUP BY aml.account_id, EXTRACT(MONTH FROM aml.date), am.move_type
            """,
            (company.id, start, end),
        )
        movements = {}
        for account_id, month, move_type, debit, credit, balance in self.env.cr.fetchall():
            movements.setdefault(account_id, {}).setdefault(month, {})[move_type] = {
                'debit': debit or 0.0,
                'credit': credit or 0.0,
                'balance': balance or 0.0,
            }

        account_month = {}
        for account_id, months in movements.items():
            for month, move_types in months.items():
                account_month.setdefault(account_id, {})[month] = {
                    'debit': sum(value['debit'] for value in move_types.values()),
                    'credit': sum(value['credit'] for value in move_types.values()),
                    'balance': sum(value['balance'] for value in move_types.values()),
                }
        return account_month, movements

    def _get_collections_by_account(self, company, start, end, cash_accounts):
        """Return the gross receipts (debits) per liquidity account and month.

        Journal entries that touch more than one liquidity account are considered
        internal transfers and are ignored so that a transfer is not counted twice.
        """
        if not cash_accounts:
            return {}

        self.env.cr.execute(
            """
            SELECT aml.move_id,
                   aml.account_id,
                   EXTRACT(MONTH FROM aml.date)::int AS month,
                   SUM(aml.debit) AS debit,
                   SUM(aml.credit) AS credit
            FROM account_move_line aml
            JOIN account_move am ON am.id = aml.move_id
            WHERE am.state = 'posted'
              AND am.company_id = %s
              AND aml.date >= %s
              AND aml.date < %s
              AND aml.account_id = ANY(%s)
            GROUP BY aml.move_id, aml.account_id, EXTRACT(MONTH FROM aml.date)
            """,
            (company.id, start, end, cash_accounts.ids),
        )
        rows = self.env.cr.fetchall()

        move_accounts = {}
        for move_id, account_id, _month, _debit, _credit in rows:
            move_accounts.setdefault(move_id, set()).add(account_id)

        result = {}
        for move_id, account_id, month, debit, _credit in rows:
            if len(move_accounts.get(move_id, set())) > 1:
                continue
            result.setdefault(account_id, {})
            result[account_id][month] = result[account_id].get(month, 0.0) + (debit or 0.0)
        return result

    def _get_previous_collections(self, company, year, month):
        """Return receipts during *month* that settled invoices from earlier periods."""
        start = date(year, month, 1)
        end = start + relativedelta(months=1)
        self.env.cr.execute(
            """
            SELECT p.id,
                   p.amount,
                   inv.date AS invoice_date,
                   SUM(apr.amount) AS matched_amount
            FROM account_payment p
            JOIN account_move pm ON pm.id = p.move_id
            JOIN account_move_line pml ON pml.move_id = pm.id
            JOIN account_account pacc
              ON pacc.id = pml.account_id
             AND pacc.account_type = 'asset_receivable'
            JOIN account_partial_reconcile apr ON apr.credit_move_id = pml.id
            JOIN account_move_line invl ON invl.id = apr.debit_move_id
            JOIN account_move inv ON inv.id = invl.move_id
            WHERE p.payment_type = 'inbound'
              AND p.date >= %s
              AND p.date < %s
              AND p.company_id = %s
              AND pm.state = 'posted'
              AND inv.move_type IN ('out_invoice', 'out_refund')
            GROUP BY p.id, p.amount, inv.date
            """,
            (start, end, company.id),
        )
        previous = 0.0
        for _payment_id, _amount, invoice_date, matched_amount in self.env.cr.fetchall():
            if not invoice_date or not matched_amount:
                continue
            if invoice_date.year < year or (
                invoice_date.year == year and invoice_date.month < month
            ):
                previous += matched_amount
        return max(previous, 0.0)

    # ------------------------------------------------------------------
    # Section builders
    # ------------------------------------------------------------------
    def _build_sales_section(self, movements, income_accounts):
        gross_values = []
        credit_values = []
        net_values = []
        for month in range(1, 13):
            gross = 0.0
            credit_notes = 0.0
            for account in income_accounts:
                for move_type, values in movements.get(account.id, {}).get(month, {}).items():
                    amount = values['credit'] - values['debit']
                    if move_type == 'out_refund':
                        credit_notes += amount
                    else:
                        gross += amount
            gross_values.append(gross)
            credit_values.append(credit_notes)
            net_values.append(gross + credit_notes)

        sales_line = self._make_line('Sales', gross_values, key='sales')
        credit_line = self._make_line(
            'Less Credit Notes', credit_values, kind='credit', key='credit_notes'
        )
        net_line = self._make_line('Net Sales', net_values, kind='subtotal', key='net_sales')
        return {
            'key': 'sales',
            'name': 'SALES',
            'lines': [sales_line, credit_line, net_line],
            'total_line': net_line,
            'net_line': net_line,
            'credit_line': credit_line,
        }

    def _build_collections_section(
        self, company, year, start, end, accounts, cash_accounts, cash_month, show_zero
    ):
        config_lines = self.env['mp.management.report.line'].search([
            ('section', '=', 'collections'),
            ('active', '=', True),
            '|',
            ('company_id', '=', False),
            ('company_id', '=', company.id),
        ])
        mapped_account_ids = set()
        lines = []
        for config_line in config_lines:
            line_accounts = self._resolve_line_accounts(config_line, company, accounts)
            mapped_account_ids.update(line_accounts.ids)
            values = [
                sum(cash_month.get(account.id, {}).get(month, 0.0) for account in line_accounts)
                for month in range(1, 13)
            ]
            if (
                not show_zero
                and not config_line.always_show
                and all(abs(value) < 0.005 for value in values)
            ):
                continue
            lines.append(
                self._make_line(
                    config_line.name,
                    values,
                    key='collection_%s' % config_line.id,
                )
            )

        other_values = [0.0] * 12
        for account in cash_accounts:
            if account.id in mapped_account_ids:
                continue
            for month in range(1, 13):
                other_values[month - 1] += cash_month.get(account.id, {}).get(month, 0.0)
        if any(abs(value) >= 0.005 for value in other_values):
            lines.append(self._make_line('OTHER COLLECTIONS', other_values, key='other_collections'))

        total_values = [0.0] * 12
        for account in cash_accounts:
            for month in range(1, 13):
                total_values[month - 1] += cash_month.get(account.id, {}).get(month, 0.0)

        previous_values = []
        for month in range(1, 13):
            previous = self._get_previous_collections(company, year, month)
            total = total_values[month - 1]
            previous_values.append(max(0.0, min(previous, total)))
        current_values = [
            total_values[month] - previous_values[month] for month in range(12)
        ]

        total_line = self._make_line('TOTAL COLLECTIONS', total_values, kind='total', key='total_collections')
        current_line = self._make_line(
            '- Current Month Collections',
            current_values,
            kind='normal',
            indent=True,
            key='current_collections',
        )
        previous_line = self._make_line(
            '- Previous Months',
            previous_values,
            kind='normal',
            indent=True,
            key='previous_collections',
        )

        return {
            'key': 'collections',
            'name': 'COLLECTIONS ANALYSIS',
            'lines': lines + [total_line, current_line, previous_line],
            'total_line': total_line,
            'current_line': current_line,
            'previous_line': previous_line,
        }

    def _build_expenses_section(self, company, accounts, expense_accounts, account_month, show_zero):
        config_lines = self.env['mp.management.report.line'].search([
            ('section', '=', 'expenses'),
            ('active', '=', True),
            '|',
            ('company_id', '=', False),
            ('company_id', '=', company.id),
        ])
        mapped_account_ids = set()
        lines = []
        for config_line in config_lines:
            line_accounts = self._resolve_line_accounts(config_line, company, accounts)
            mapped_account_ids.update(line_accounts.ids)
            values = [
                sum(
                    account_month.get(account.id, {}).get(month, {}).get('balance', 0.0)
                    for account in line_accounts
                )
                for month in range(1, 13)
            ]
            if (
                not show_zero
                and not config_line.always_show
                and all(abs(value) < 0.005 for value in values)
            ):
                continue
            lines.append(
                self._make_line(
                    config_line.name,
                    values,
                    key='expense_%s' % config_line.id,
                    always_show=config_line.always_show,
                )
            )

        other_values = [0.0] * 12
        for account in expense_accounts:
            if account.id in mapped_account_ids:
                continue
            for month in range(1, 13):
                other_values[month - 1] += account_month.get(account.id, {}).get(month, {}).get(
                    'balance', 0.0
                )
        if any(abs(value) >= 0.005 for value in other_values):
            lines.append(self._make_line('OTHER EXPENSES', other_values, key='other_expenses'))

        total_values = [0.0] * 12
        for account in expense_accounts:
            for month in range(1, 13):
                total_values[month - 1] += account_month.get(account.id, {}).get(month, {}).get(
                    'balance', 0.0
                )

        total_line = self._make_line('TOTAL EXPENSES', total_values, kind='total', key='total_expenses')
        return {
            'key': 'expenses',
            'name': 'EXPENSES',
            'lines': lines + [total_line],
            'total_line': total_line,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _resolve_line_accounts(self, line, company, accounts):
        if line.account_ids:
            return line.account_ids.filtered(
                lambda account: company in account.company_ids
            )

        result = self.env['account.account']
        codes = [
            code.strip()
            for code in (line.account_codes or '').split(',')
            if code.strip()
        ]
        if codes:
            code_map = {}
            for account in accounts:
                if account.code:
                    code_map.setdefault(account.code, account)
            for code in codes:
                if code in code_map:
                    result |= code_map[code]

        if not result and line.account_name_filter:
            needle = line.account_name_filter.lower()
            result = accounts.filtered(
                lambda account: needle in (account.name or '').lower()
            )
        return result

    def _get_address_lines(self, company):
        partner = company.partner_id
        lines = []
        if partner.street:
            lines.append(partner.street)
        if partner.street2:
            lines.append(partner.street2)
        city_line = ' '.join(
            part for part in (partner.city, partner.zip) if part
        )
        if city_line:
            lines.append(city_line)
        if partner.country_id:
            lines.append(partner.country_id.name)
        lines.append('Tax ID: %s' % (partner.vat or ''))
        return lines

    @api.model
    def _format_amount(self, value, dash_zero=False):
        value = round(value or 0.0, 2)
        if dash_zero and abs(value) < 0.005:
            return '-'
        return '{:,.2f}'.format(value)

    def _format_cells(self, values):
        cells = []
        for value in values:
            value = round(value or 0.0, 2)
            cells.append({
                'value': value,
                'display': '-' if abs(value) < 0.005 else self._format_amount_parens(value),
                'display_plain': self._format_amount(value, dash_zero=False),
                'display_parens': self._format_amount_parens(value),
                'negative': value < -0.004,
                'zero': abs(value) < 0.005,
            })
        return cells

    @api.model
    def _format_amount_parens(self, value):
        value = round(value or 0.0, 2)
        if abs(value) < 0.005:
            return '0.00'
        if value < 0:
            return '({:,.2f})'.format(abs(value))
        return '{:,.2f}'.format(value)

    def _make_line(self, name, values, kind='normal', indent=False, always_show=False, key=None):
        values = [round(value or 0.0, 2) for value in values]
        total = round(sum(values), 2)
        return {
            'name': name,
            'key': key or name,
            'values': values,
            'total': total,
            'cells': self._format_cells(values),
            'total_cell': self._format_cells([total])[0],
            'kind': kind,
            'indent': indent,
            'always_show': always_show,
        }
