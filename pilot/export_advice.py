"""Fixed next steps for rejected layouts. Never interpret or echo source values."""
import re

# Only used after rejection. Share the same ordered vocabulary with preflight.
GUIDES = (
    dict(kind='coverage', words='account accounts subaccount payer organization org workspace project subscription tenant allocation',
         title='Check which accounts are included',
         detail='Choose one verified account set in the source and export daily charges for it. '
                'Never add a payer total to its child charges. Keep the same filters each period.'),
    dict(kind='units', words='cents cent micros micro minor millis millicents',
         title='Check the money units',
         detail='Request daily amounts in major currency units, such as dollars. '
                'Renaming a cents or micros column would change the bill.'),
    dict(kind='ledger', words='paid payment payments refund refunds tax taxes vat gst credit credits balance discount rebate settlement',
         title='Separate charges from settlement',
         detail='Use a daily charges report. Keep payments, adjustments and taxes separate. '
                'Do not turn an amount paid or a balance into spend.'),
    dict(kind='meter', words='token tokens seat seats quantity requests usage model sku price count',
         title='Find the billed amounts',
         detail='Choose daily monetary charges in the billing portal. Usage counts and unit prices alone cannot establish billed spend.'),
    dict(kind='invoice', words='invoice subtotal total due',
         title='Find the daily breakdown',
         detail='Request daily charges by provider. Keep the invoice for checking the total. Do not spread a summary across dates.'),
)


def advice(header, fallback):
    words = set()
    for value in header[:64]:
        name = re.sub('([a-z])([A-Z])', r'\1 \2', str(value)[:128])
        words.update(re.findall('[a-z]+', name.lower()))
    for guide in GUIDES:
        if words.intersection(guide['words'].split()):
            return f"{guide['title']}. {guide['detail']}"
    return fallback
