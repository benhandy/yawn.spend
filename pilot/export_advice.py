"""Fixed next steps for rejected layouts. Never interpret or echo source values."""
import re

# Only used after rejection. Share the same ordered vocabulary with preflight.
LAYOUT = {
    'regional': dict(kind='regional', title='Check the export locale',
                     detail='Export comma-separated CSV with a decimal point. Do not replace separators by hand.'),
    'first': dict(kind='first', title='Start with the headings',
                  detail='Choose a daily table with four headings in row 1. Keep cover pages and report titles separate.'),
    'currency': dict(kind='currency', title='Resolve the currency columns',
                     detail='Verify which currency belongs to each amount. Request one billing currency per export.'),
}

GUIDES = (
    dict(kind='commitment', words='capacity commitment commitments reservation prepaid',
         title='Check the commitment schedule',
         detail='Request daily billed charges. Do not add an upfront fee to the usage it covers.'),
    dict(kind='statement', words='due received debit wallet',
         title='Separate settlement from spend',
         detail='Request daily billed charges. Funding, balances and payments cannot establish daily spend.'),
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
    layout = None
    if len(header) == 1:
        layout = 'regional' if ';' in str(header[0]) else 'first'
    elif sum(str(v).strip().lower() == 'currency' for v in header[:64]) > 1:
        layout = 'currency'
    if layout:
        guide = LAYOUT[layout]
        return f"{guide['title']}. {guide['detail']}"
    words = set()
    for value in header[:64]:
        name = re.sub('([a-z])([A-Z])', r'\1 \2', str(value)[:128])
        words.update(re.findall('[a-z]+', name.lower()))
    for guide in GUIDES:
        if words.intersection(guide['words'].split()):
            return f"{guide['title']}. {guide['detail']}"
    return fallback
