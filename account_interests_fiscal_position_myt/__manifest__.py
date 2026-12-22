# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    "name": "Interest Notes: the Fiscal Position of the Overdue Invoice and the "
    "Customer's Words",
    "summary": "Interest notes with the fiscal position of the overdue invoices and "
    "customer texts",
    "version": "20.0.1.1.1",
    "category": "Accounting/Accounting",
    "author": "MYTOS",
    "website": "https://github.com/mytos-ar/mytos-open-addons",
    "license": "AGPL-3",
    "development_status": "Beta",
    "depends": ["account_interests", "l10n_ar"],
    "data": ["views/report_invoice.xml"],
    # wherever the interests module is, in an Argentine company, its note follows the
    # overdue invoices and reads well
    "auto_install": True,
}
