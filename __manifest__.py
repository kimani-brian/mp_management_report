# -*- coding: utf-8 -*-
{
    'name': 'Management Report',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Monthly management report with sales, collections and expenses',
    'description': """
Management Report
=================
Adds a Management Report under Accounting > Reporting.

Features
--------
* Filter the report by year.
* Monthly Sales, Collections Analysis and Expenses in one view.
* Export to Excel using the Mediearth management report layout.
* Export to a branded PDF with the company logo, address and month period.
* Configurable report lines mapped to account codes or account names.
""",
    'author': 'Mobipine',
    'website': 'https://mobipine.com',
    'license': 'LGPL-3',
    'depends': ['account'],
    'assets': {
        'web.assets_backend': [
            'mp_management_report/static/src/management_report_action.js',
        ],
    },
    'data': [
        'security/ir.model.access.csv',
        'data/management_report_line_data.xml',
        'report/management_report_report.xml',
        'views/management_report_page.xml',
        'views/management_report_line_views.xml',
        'views/management_report_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
