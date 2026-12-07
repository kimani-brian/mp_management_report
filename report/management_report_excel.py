# -*- coding: utf-8 -*-
import io

try:
    import xlsxwriter
except ImportError:  # pragma: no cover - xlsxwriter is available in Odoo
    xlsxwriter = None


def generate_excel(report):
    """Build the Management Report workbook and return the file content."""
    if xlsxwriter is None:
        raise RuntimeError(
            'The xlsxwriter Python package is required to export the Management Report.'
        )
    output = io.BytesIO()
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet('Management Report %s' % report['year'])
    workbook.set_properties({
        'title': report['title'],
        'subject': 'Management Report',
        'author': report['company_name'],
        'company': report['company_name'],
    })

    # ------------------------------------------------------------------
    # Formats
    # ------------------------------------------------------------------
    title_fmt = workbook.add_format({
        'bold': True, 'font_size': 13, 'font_color': '#1B4F72',
        'align': 'center', 'valign': 'vcenter',
    })
    header_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'font_color': '#FFFFFF',
        'bg_color': '#2E86C1', 'border': 1, 'align': 'center',
        'valign': 'vcenter', 'text_wrap': True,
    })
    section_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#D5F5E3',
        'border': 1, 'valign': 'vcenter',
    })
    label_fmt = workbook.add_format({
        'font_size': 11, 'border': 1, 'valign': 'bottom',
    })
    label_indent_fmt = workbook.add_format({
        'font_size': 11, 'border': 1, 'valign': 'bottom', 'indent': 2,
    })
    num_fmt = workbook.add_format({
        'font_size': 11, 'num_format': '#,##0.00', 'border': 1,
        'align': 'right', 'valign': 'bottom',
    })
    num_credit_fmt = workbook.add_format({
        'font_size': 11, 'num_format': '#,##0.00', 'border': 1,
        'align': 'right', 'valign': 'bottom', 'font_color': '#C0392B',
    })
    label_subtotal_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#EBF5FB',
        'border': 1, 'align': 'right', 'valign': 'bottom',
    })
    num_subtotal_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#EBF5FB',
        'border': 1, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom',
    })
    label_total_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#D6EAF8',
        'border': 1, 'align': 'right', 'valign': 'bottom',
    })
    num_total_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#D6EAF8',
        'border': 1, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom',
    })
    label_gross_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#FCF3CF',
        'border': 1, 'align': 'right', 'valign': 'bottom',
    })
    num_gross_pos_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#FCF3CF',
        'border': 1, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom', 'font_color': '#1E8449',
    })
    num_gross_neg_fmt = workbook.add_format({
        'bold': True, 'font_size': 10, 'bg_color': '#FCF3CF',
        'border': 1, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom', 'font_color': '#C0392B',
    })
    label_cash_fmt = workbook.add_format({
        'bold': True, 'font_size': 11, 'bg_color': '#F7DC6F',
        'border': 2, 'align': 'right', 'valign': 'bottom',
    })
    num_cash_pos_fmt = workbook.add_format({
        'bold': True, 'font_size': 11, 'bg_color': '#F7DC6F',
        'border': 2, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom', 'font_color': '#1E8449',
    })
    num_cash_neg_fmt = workbook.add_format({
        'bold': True, 'font_size': 11, 'bg_color': '#F7DC6F',
        'border': 2, 'num_format': '#,##0.00', 'align': 'right',
        'valign': 'bottom', 'font_color': '#C0392B',
    })

    # ------------------------------------------------------------------
    # Column widths / page setup
    # ------------------------------------------------------------------
    worksheet.set_column('A:A', 30)
    worksheet.set_column('B:M', 15)
    worksheet.set_column('N:N', 15)
    worksheet.freeze_panes(3, 1)
    worksheet.set_landscape()
    worksheet.set_paper(9)  # A4
    worksheet.fit_to_pages(1, 0)
    worksheet.set_margins(0.25, 0.25, 0.35, 0.35)
    worksheet.repeat_rows(0, 2)

    # ------------------------------------------------------------------
    # Title and month headers
    # ------------------------------------------------------------------
    worksheet.merge_range('A1:N1', report['title'], title_fmt)
    worksheet.set_row(0, 24)

    for column in range(1, 13):
        worksheet.write(2, column, report['months'][column - 1]['label'], header_fmt)
    worksheet.write(2, 13, report['year_total_label'], header_fmt)
    worksheet.set_row(2, 22)

    row = 4

    # ------------------------------------------------------------------
    # Sales
    # ------------------------------------------------------------------
    worksheet.merge_range(row, 0, row, 13, report['sales']['name'], section_fmt)
    worksheet.set_row(row, 18)
    row += 1
    row = _write_line(worksheet, row, report['sales']['lines'][0],
                      label_fmt, num_fmt)
    row = _write_line(worksheet, row, report['sales']['lines'][1],
                      label_fmt, num_credit_fmt)
    row = _write_line(worksheet, row, report['sales']['lines'][2],
                      label_subtotal_fmt, num_subtotal_fmt)
    row += 1  # blank row

    # ------------------------------------------------------------------
    # Collections
    # ------------------------------------------------------------------
    worksheet.merge_range(row, 0, row, 13, report['collections']['name'], section_fmt)
    worksheet.set_row(row, 18)
    row += 1
    for line in report['collections']['lines']:
        if line['key'] == 'total_collections':
            row = _write_line(worksheet, row, line,
                              label_subtotal_fmt, num_subtotal_fmt)
        elif line['indent']:
            row = _write_line(worksheet, row, line,
                              label_indent_fmt, num_fmt)
        else:
            row = _write_line(worksheet, row, line, label_fmt, num_fmt)
    row += 1  # blank row

    # ------------------------------------------------------------------
    # Expenses
    # ------------------------------------------------------------------
    worksheet.merge_range(row, 0, row, 13, report['expenses']['name'], section_fmt)
    worksheet.set_row(row, 18)
    row += 1
    for line in report['expenses']['lines']:
        if line['key'] == 'total_expenses':
            row = _write_line(worksheet, row, line,
                              label_total_fmt, num_total_fmt)
        elif line['indent']:
            row = _write_line(worksheet, row, line,
                              label_indent_fmt, num_fmt)
        else:
            row = _write_line(worksheet, row, line, label_fmt, num_fmt)
    row += 1  # blank row

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    gross = report['summary'][0]
    row = _write_summary_line(
        worksheet, row, gross, label_gross_fmt,
        num_gross_pos_fmt, num_gross_neg_fmt,
    )
    row += 1  # blank row
    net_cash = report['summary'][1]
    _write_summary_line(
        worksheet, row, net_cash, label_cash_fmt,
        num_cash_pos_fmt, num_cash_neg_fmt,
    )

    workbook.close()
    return output.getvalue()


def _write_line(worksheet, row, line, label_format, number_format):
    worksheet.write(row, 0, line['name'], label_format)
    for month_index, value in enumerate(line['values']):
        worksheet.write_number(row, month_index + 1, value, number_format)
    worksheet.write_number(row, 13, line['total'], number_format)
    return row + 1


def _write_summary_line(worksheet, row, line, label_format,
                        positive_format, negative_format):
    worksheet.write(row, 0, line['name'], label_format)
    for month_index, value in enumerate(line['values']):
        number_format = negative_format if value < 0 else positive_format
        worksheet.write_number(row, month_index + 1, value, number_format)
    number_format = negative_format if line['total'] < 0 else positive_format
    worksheet.write_number(row, 13, line['total'], number_format)
    return row + 1
