import json

def bill(month=2,service='Azure OpenAI',meter='alpha',days=None):
    n = 31 if month==1 else 29
    t=f'2024-0{month}-'
    header='invoiceId,billingAccountId,billingProfileId,billingPeriodStartDate,billingPeriodEndDate,date,SubscriptionId,meterId,meterCategory,publisherType,chargeType,billingCurrency,pricingModel,costInBillingCurrency'
    rows=[header]
    for i in range(1,(days or n)+1):
        value='1.50' if month==1 else '2.25' if i<=12 else '1.75'
        rows.append(f'I{month},AC-9,P-1,{t}01,{t}{n},{t}{i:02d},Sub-44,{meter},{service},Microsoft,Usage,USD,OnDemand,{value}')
    return ('\n'.join(rows)+'\n').encode()
def invoice(total=60,profile='P-1'):
    base='/providers/Microsoft.Billing/billingAccounts/AC-9'
    p=dict(billingProfileId=base+'/billingProfiles/'+profile,documentType='Invoice',isMonthlyInvoice=True,status='Due',invoicePeriodStartDate='2024-02-01T00:00:00Z',invoicePeriodEndDate='2024-02-29T00:00:00Z')
    for k,v in dict(azurePrepaymentApplied=0,creditAmount=0,freeAzureCreditApplied=0,subTotal=55.55,taxAmount=4.45,totalAmount=total,billedAmount=55.55,amountDue=total).items():
        p[k]=dict(currency='USD',value=v)
    return json.dumps(dict(name='I2',id=base+'/invoices/I2',type='Microsoft.Billing/billingAccounts/invoices',properties=p)).encode()
