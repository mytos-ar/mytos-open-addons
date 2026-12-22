This module changes the interest notes of `account_interests`:

- The note takes the fiscal position of the overdue invoices it charges (the one of the
  largest part of the debt when they differ), not the one of the customer's form.
- Taxes are taken as on an invoice: a branch uses the ones of its parent company.
- The note is written for the customer: the period and the rate as a percentage, each
  line by what it charges and its price in cents, without the module's reference on the
  report and the email.
