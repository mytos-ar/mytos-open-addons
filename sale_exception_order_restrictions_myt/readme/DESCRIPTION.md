This module adds rules to the sale exception engine (`sale_exception`) that stop the
confirmation of a sales order when it differs from the customer's form, and restricts
changes to confirmed orders:

- Payment terms and delivery method other than the customer's.
- The customer's purchase order number, when the customer requires it.
- Expired quotations, with their old prices.
- Decimal quantities of products counted in units.
- Confirmed orders locked, and no cancelling of delivered or invoiced orders.
- Optional rules: credit limit and incomplete customer forms.
