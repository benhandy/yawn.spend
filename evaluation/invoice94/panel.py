"""Synthetic pair oracle, independent of all product code.
Wire shape https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_invoicing_ListInvoiceSummaries.html
A held pair may already be rejected during extraction of either document.
"""
from datetime import date, timedelta
from decimal import Decimal as D
from calendar import monthrange
from copy import deepcopy
import csv
import io
import json

ENTITY = 'Amazon Web Services, Inc.'
FIELDS = ('bill/PayerAccountId lineItem/UsageAccountId lineItem/ProductCode bill/BillingPeriodStartDate '
          'bill/BillingPeriodEndDate lineItem/UsageStartDate lineItem/UsageEndDate lineItem/CurrencyCode '
          'lineItem/LineItemType lineItem/UnblendedCost identity/LineItemId bill/InvoiceId '
          'bill/BillingEntity bill/InvoicingEntity bill/BillType').split()


def render(rows, fields=FIELDS):
    f = io.StringIO(newline='')
    w = csv.writer(f)
    w.writerow(fields)
    w.writerows(rows)
    return f.getvalue()


def build(i):
    # Price schedule and separate issuer-side residuals. Never deduce a
    # signed discrepancy from gross, nor estimate taxes from CUR.
    year, month = 2023 + i//12, i%12+1
    days = monthrange(year, month)[1]
    start = date(year, month, 1)
    def stamp(d):
        return (start + timedelta(days=d)).isoformat() + 'T00:00:00Z'
    account = f'{78123000000+i:012}'
    inv = str(9000123400+i)
    costs = [D(100+(i*317+d*71)%13113)/100 for d in range(days)]
    delta = D(('0.00','0.01','-0.01','63.14','-32.97')[i%5])
    tax = D(i*319%7431)/100 if i%4 else D('0.00')
    before = sum(costs) + delta
    gross = before + tax
    expected = tuple(format(x,'.2f') for x in (before,tax,gross,delta))
    b = {'Taxes':{'TotalAmount':expected[1]}}
    if i%2:
        b['SubTotalAmount'] = expected[0]
    if i%3 == 1:
        b.update(Discounts={'TotalAmount':'0.00'}, Fees={'TotalAmount':'0.00'})
    summary = dict(AccountId=account, InvoiceId=inv, InvoiceType='INVOICE', BillType='ANNIVERSARY',
                   Entity=dict(BillingEntity='AWS', InvoicingEntity=ENTITY),
                   BillingPeriod=dict(Month=month, Year=year),
                   BaseCurrencyAmount=dict(CurrencyCode='USD', TotalAmount=expected[2],
                                           TotalAmountBeforeTax=expected[0], AmountBreakdown=b))
    if i%3 == 2:
        summary.update(BillSourceAccounts=[account], BillSourceAccountsTotalCount=1)
    rows = [[account,account,'AmazonBedrock',stamp(0),stamp(days),stamp(d),stamp(d+1),
             'USD','Usage',format(cost,'.2f'),f'line{i}D{d}',inv,'AWS',ENTITY,'Anniversary']
            for d,cost in enumerate(costs)]
    return {'InvoiceSummaries':[summary]},rows,expected


def cases():
    for i in range(72):
        doc, rows, expected = build(i)
        if i%2:
            rows.reverse()
        fields = FIELDS if i%4 else FIELDS[:12]
        yield f'pair-{i}',json.dumps(doc,sort_keys=i%2==1),render([r[:len(fields)] for r in rows],fields),expected
    for i in (1, 23):
        doc, rows, expected = build(i)
        s = doc['InvoiceSummaries'][0]
        cur = render(rows)
        js = json.dumps(doc)
        tag = f'issue-{i}-'
        for k,v in [('NextToken','more'),('InvoiceSummaries',[]),('InvoiceSummaries',[s,s]),
                    ('InvoiceSummaries',s),('InvoiceSummaries',[None])]:
            yield tag+k+str(len(str(v))),json.dumps({**doc,k:v}),cur,None
        paths = {
            'InvoiceId':['',None,'9000222299',1234],
            'AccountId':['','999999999999','0012',123456789012],
            'BillingPeriod':[None,[]],
            'BillingPeriod.Month':[True,str(i%12+1),0,13,8],
            'BillingPeriod.Year':[2020,'2023',None],
            'InvoiceType':['CREDIT_MEMO','TAX_INVOICE','CANCELLED',None],
            'BillType':['PURCHASE','REFUND','ADJUSTMENT'],
            'Entity':[{},None],
            'Entity.BillingEntity':['AWS Marketplace','',None],
            'Entity.InvoicingEntity':['Different Inc.','',None],
            'BaseCurrencyAmount':[None,[]],
            'BaseCurrencyAmount.CurrencyCode':['CAD','EUR',None],
            'BaseCurrencyAmount.AmountBreakdown':[{},None],
            'BaseCurrencyAmount.AmountBreakdown.Taxes':[{},None],
        }
        for p,original in zip(('TotalAmountBeforeTax','AmountBreakdown.Taxes.TotalAmount','TotalAmount'),expected):
            paths['BaseCurrencyAmount.'+p]=[None,True,'',str(D(original)+D('.01')),float(original),
                                            '+'+original, original+'e0','-'+original, original+'1']
        for path,changes in paths.items():
            for n,value in enumerate([Ellipsis]+changes):
                clone = deepcopy(doc)
                node = clone['InvoiceSummaries'][0]
                *parts, key = path.split('.')
                for part in parts:
                    node=node[part]
                if value is Ellipsis:
                    del node[key]
                else:
                    node[key]=value
                yield tag+path+str(n), json.dumps(clone),cur,None
        a = s['AccountId']
        for n,patch in enumerate([
            dict(BillSourceAccounts=[a,'999999999999'],BillSourceAccountsTotalCount=2),
            dict(BillSourceAccounts=['999999999999'],BillSourceAccountsTotalCount=1),
            dict(BillSourceAccounts=[a],BillSourceAccountsTotalCount=2),
            dict(BillSourceAccounts=[a],BillSourceAccountsTotalCount=True),
            dict(BillSourceAccounts=[a]),dict(BillSourceAccountsTotalCount=1),
            dict(PaymentCurrencyAmount=dict(CurrencyCode='GBP',TotalAmount='30.00')),
            dict(OriginalInvoiceId='8901234'),dict(InvoiceStatus='CANCELLED'),
        ]):
            item = {k:v for k,v in s.items() if not k.startswith('BillSource')}
            yield tag+'metadata'+str(n), json.dumps(dict(InvoiceSummaries=[{**item,**patch}])),cur,None
        for n,patch in enumerate([
            dict(SubTotalAmount='0.01'),dict(Discounts={'TotalAmount':'1.00'}),
            dict(Fees={'TotalAmount':'4.00'}),dict(Credits={'TotalAmount':'5.00'}),
            dict(Taxes={'TotalAmount':expected[1],'Breakdown':[{'Amount':'123456.00'}]})
        ]):
            clone=deepcopy(doc)
            clone['InvoiceSummaries'][0]['BaseCurrencyAmount']['AmountBreakdown'].update(patch)
            yield tag+'breakdown'+str(n),json.dumps(clone),cur,None
        clone=deepcopy(doc)
        clone['InvoiceSummaries'][0]['BaseCurrencyAmount']['CurrencyExchangeDetails']=dict(
            Rate='1.6',SourceCurrencyCode='EUR',TargetCurrencyCode='USD')
        yield tag+'fx',json.dumps(clone),cur,None
        for n,blob in enumerate(['', '%PDF-1.7','PK\x03\x04sheet.xml', cur, js[:-1], js+js,
                                 js.replace('"TotalAmount":','"TotalAmount":"999.00","TotalAmount":',1),
                                 js.replace('"InvoiceId":','"InvoiceId":"999","InvoiceId":'),
                                 json.dumps(s),json.dumps([s])]):
            yield tag+'format'+str(n),blob,cur,None
        for n,blob in enumerate([render(rows[:-1]),render(rows[1:]),render(rows[:6]+rows[7:]),
                                 render(rows+[rows[0]]),render([r[:11] for r in rows],FIELDS[:11]),
                                 render([r+[r[11]] for r in rows],FIELDS+['bill/InvoiceId']),
                                 js,'%PDF-1.7','PK\x03\x04', '']):
            yield tag+'cost-format'+str(n),js,blob,None
        for col,value in enumerate(['999999999999','999999999999','AmazonEC2','2021-03-01T00:00:00Z',
                                    '2021-04-01T00:00:00Z','','','AUD','Credit','-2.50',rows[0][10],
                                    '8888888888','Marketplace','Other Inc.','Refund']):
            clone=deepcopy(rows)
            clone[-1][col]=value
            yield tag+'mixed-'+str(col),js,render(clone),None
            if col in (0,1,7,8,11,12,13,14):
                for r in clone:
                    r[col]=value
                yield tag+'conflict-'+str(col),js,render(clone),None
        yield tag+'empty-invoice',js,render([r[:11]+['']+r[12:] for r in rows]),None
