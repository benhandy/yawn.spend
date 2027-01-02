"""Independent synthetic holdout. AWS legacy CUR and FOCUS 1.0 column subsets.
No real exports or provider credentials. Each expected daily sum is assigned
in integer cents BEFORE encoding rows. A hold means no automatic projection.
"""
import calendar
import csv
from datetime import date, timedelta
from io import StringIO
import random

CUR = ("identity/LineItemId bill/PayerAccountId lineItem/UsageAccountId "
       "lineItem/ProductCode lineItem/CurrencyCode bill/BillingPeriodStartDate "
       "bill/BillingPeriodEndDate lineItem/UsageStartDate lineItem/UsageEndDate "
       "lineItem/LineItemType lineItem/UnblendedCost").split()
FOCUS = ("ProviderName BillingAccountId SubAccountId ServiceName BillingCurrency "
         "BillingPeriodStart BillingPeriodEnd ChargePeriodStart ChargePeriodEnd "
         "ChargeCategory BilledCost ChargeClass").split()
SERVICES = [('Microsoft Azure','Azure OpenAI'), ('Google Cloud','Vertex AI'),
            ('Amazon Web Services','Amazon Bedrock'), ('Oracle Cloud','Generative AI')]


def amount(n, digits=2):
    return f'{n // 10**digits}.{n % 10**digits:0{digits}d}'


def month(cur, *, year=2024, m=2, prefix=None, split=1, seed=1, scope=0,
          zero=False, rate=None, precision=2, payer='003100550012',
          account='930020080099', service=None):
    start = date(year, m, 1)
    days = calendar.monthrange(year, m)[1]
    end = start + timedelta(days=days)
    provider, item = SERVICES[scope]
    rows, expected = [], []
    def stamp(d, h=0):
        return f'{d}T{h:02d}:00:00Z'
    for i in range(prefix or days):
        d = start + timedelta(days=i)
        cents = 0 if zero else rate if rate is not None else (seed*113 + i*i*19) % 95671
        expected.append([str(d), amount(cents)])
        units = cents * 10**(precision - 2)
        q, r = divmod(units, split)
        for j in range(split):
            a = stamp(d, 24*j//split)
            b = stamp(d, 24*(j+1)//split) if j+1 < split else stamp(d+timedelta(days=1))
            rows.append([f'line-{i+1}-{j}' if cur else provider, payer, account,
                         service or ('AmazonBedrock' if cur else item), 'USD',
                         stamp(start), stamp(end), a, b, 'Usage',
                         amount(q + int(j < r), precision)] + ([] if cur else ['']))
    return (CUR if cur else FOCUS).copy(), rows, expected


def render(head, rows, *, bom=False, delim=',', quote=False, eol='\r\n'):
    stream = StringIO(newline='')
    w = csv.writer(stream, delimiter=delim, lineterminator=eol,
                   quoting=csv.QUOTE_ALL if quote else csv.QUOTE_MINIMAL)
    w.writerows([head, *rows])
    return ('\ufeff' if bom else '') + stream.getvalue()


def cases():
    for cur in [True, False]:
        label = 'cur-' if cur else 'focus-'
        for n in range(24):
            head, rows, expect = month(cur, year=2024+n//12, m=n%12+1,
                seed=n+3, scope=n%4, split=1+n%3, precision=[2,4,8,6][n%4])
            rng = random.Random(713+n)
            order = list(range(len(head)))
            if n%3:
                rng.shuffle(order)
            if n%4:
                rng.shuffle(rows)
            def permute(row):
                return [row[k] for k in order]
            yield label+f'cycle-{n}', render(permute(head),list(map(permute,rows)),
                bom=n%4==2,quote=n%5==3,eol='\n' if n%2 else '\r\n'), expect
        for name, args in [('leap',{}), ('ordinary',dict(year=2025)),
                ('single-day',dict(prefix=1)), ('prefix',dict(prefix=14)),
                ('near-complete',dict(prefix=28)), ('zero',dict(zero=True)),
                ('pennies',dict(rate=1)), ('subcent-split',dict(split=2,precision=6,rate=1)),
                ('small-repeat',dict(rate=29)), ('large',dict(rate=189456712)),
                ('same-owner',dict(account='003100550012')), ('new-owner',dict(m=3,payer='003100550013')),
                ('other-workspace',dict(m=3,account='930020080098')),
                ('march',dict(m=3)), ('different-service',dict(m=3,service='Compute')),
                ('corrected',dict(seed=3)), ('other-month',dict(m=6))]:
            h, rows, expect = month(cur, **args)
            yield label+name, render(h,rows), expect
        h, rows, expect = month(cur)
        if not cur:
            hh, rr, ee = month(False, m=3)
            for r in rr:
                r[0]='Google Cloud'
            yield label+'other-provider', render(hh,rr), ee
        for i, col in enumerate(h):
            yield label+'missing-'+str(i), render(h[:i]+h[i+1:], [r[:i]+r[i+1:] for r in rows]), None
            if i != 11:
                a = [r.copy() for r in rows]
                a[-1][i] = ''
                yield label+'blank-'+str(i),render(h,a),None
        changes = [
            ('currency',4,'EUR'),('lowercase-currency',4,'usd'),('ambiguous-dollar',4,'$'),
            ('payer',1,'003100550014'),('subaccount',2,'930020080098'),
            ('product',3,'Compute'),('provider-or-duplicate-id',0,rows[0][0] if cur else 'Google Cloud'),
            ('formula',10,'=SUM(A1:A3)'),('negative',10,'-1.00'),('decimal-comma',10,'3,75'),
            ('thousands',10,'1,111.70'),('accounting',10,'(8.40)'),('money',10,'$7.50'),
            ('subcent',10,'0.009'),('tiny-residual',10,'4.010000000000000000000000000000000001'),
            ('not-number',10,'NaN'),('infinity',10,'Infinity'),
            ('month-shift',5,'2024-02-02T00:00:00Z'),('different-cycle',6,'2024-04-01T00:00:00Z'),
            ('excel-date',7,'45351'),('ambiguous-date',7,'02/03/2024'),('no-zone',7,'2024-02-29T00:00:00'),
            ('impossible-date',7,'2024-02-30T00:00:00Z'),('reversed',8,'2024-02-28T00:00:00Z'),
            ('empty-interval',8,rows[-1][7]),('outside',8,'2024-03-01T00:00:01Z'),
            ('cross-midnight',7,'2024-02-28T23:45:00Z')]
        if not cur:
            changes.append(('correction',11,'Correction'))
        for kind in ('Credit','Refund','Fee','Tax','Discount','SavingsPlanCoveredUsage',
                     'RIFee','Purchase','Adjustment','Commitment','Subscription','Payment',
                     'PreviousBalance','Correction','Total','UsageCorrection'):
            changes.append((kind,9,kind))
        for name, k, value in changes:
            a = [r.copy() for r in rows]
            a[-1][k] = value
            yield label+name,render(h,a),None
        for name, modified in [('duplicate',rows+[rows[3]]),('late-duplicate',rows+[rows[-1]]),
                          ('gap',rows[:3]+rows[4:]),('starts-late',rows[1:]),
                          ('short',rows[:-1]+[rows[-1][:-1]]),('wide',rows[:-1]+[rows[-1]+['100.00']]),
                          ('head-only',[]),('repeated-header',rows[:4]+[h]+rows[4:])]:
            yield label+name,render(h,modified),None
        for name, k, val in [('all-eur',4,'EUR'),('misaligned',5,'2024-01-31T00:00:00Z'),
                   ('short-cycle',6,'2024-02-29T00:00:00Z'),('long-cycle',6,'2024-03-02T00:00:00Z'),
                   ('noncalendar',5,'2024-02-01T04:00:00Z')]:
            a = [r.copy() for r in rows]
            for r in a:
                r[k]=val
            yield label+name,render(h,a),None
        for offset in ['+05:30','-08:00']:
            yield label+'zone'+offset,render(h,rows).replace(':00Z',':00'+offset),None
        for delim in [';','\t','|']:
            yield label+'delimiter-'+str(ord(delim)),render(h,rows,delim=delim),None
        yield label+'renamed-cost', render(h[:10]+['Usage amount']+h[11:],rows),None
        for name, extra, values, eligible in [
                ('annotation','x-ExportRegion',['Region, West']*len(rows),True),
                ('irrelevant','x-ReportVersion',['v3']*len(rows),True),
                ('duplicate-column',h[10],[r[10] for r in rows],False),
                ('conflicting-total','InvoiceTotal',['0.01']*len(rows),False),
                ('late-credit','AppliedCredit',['0.00']*(len(rows)-1)+['-5.00'],False),
                ('multiple-projects','ProjectId',['Alpha','Beta']*15,False),
                ('owner-ambiguity','BillingAccountId' if cur else 'bill/PayerAccountId',
                 ['100100100100']*len(rows),False)]:
            yield label+name,render(h+[extra],[r+[v] for r,v in zip(rows,values)]),expect if eligible else None
    for name, text in [
        ('workbook','PK\x03\x04[Content_Types].xml'),
        ('pdf','%PDF-1.7\nInvoice USD 1.00'),('empty',''),
        ('chat','Date,Workspace,Seats,Cost\n2024-02-01,Enterprise,5,100.00\n'),
        ('statement','Account,Payment,Previous Balance\nA,10.00,10.00\n'),
        ('json','{"Usage":"1.00"}'),('spreadsheet','<Worksheet><Row/></Worksheet>'),
        ('openai','start_time,end_time,amount.value,amount.currency,project_id\n1706745600,1706832000,2,usd,p1\n'),
        ('gcp','service.description,cost,currency,project.id\nVertex AI,3.00,USD,p2\n')]:
        yield 'unsupported-'+name,text,None


def pair_cases():
    """(source, candidate, comparable scope). Corrections are revisions, not new periods."""
    for p in ('cur-', 'focus-'):
        for other in ['march','new-owner','other-workspace','different-service','corrected','prefix']:
            yield p+'leap',p+other,other=='march'
    yield 'focus-leap','focus-other-provider',False
    yield 'cur-leap','focus-march',False
