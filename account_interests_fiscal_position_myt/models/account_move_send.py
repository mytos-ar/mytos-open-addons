# Copyright 2026 Base Lógica (baselogica.com)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import re

from markupsafe import Markup

from odoo import api, models

# the mark the interests module leaves on its notes, to find them
MARK = "Interests Invoice"
# the reference of an invoice in its email, "(with reference: ...)" as Odoo writes it,
# in any language and in a template edited by the company, as long as the mark goes
# inside its parenthesis
REFERENCE = re.compile(rf"\s*\([^()<>]*{re.escape(MARK)}\s*\)")


class AccountMoveSend(models.AbstractModel):
    _inherit = "account.move.send"

    @api.model
    def _get_default_mail_body(self, move, mail_template, mail_lang):
        """The email of an interest note, without the mark as its reference: every way
        of sending an invoice (its button, several at once, the automatic sending)
        takes its body from here."""
        body = super()._get_default_mail_body(move, mail_template, mail_lang)
        if body and move.invoice_origin == MARK:
            body = Markup(REFERENCE.sub("", body))
        return body
