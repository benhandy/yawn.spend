// Integer USD inputs and person-minutes. Keep USD-minutes until display.
const work=['Billing exports','Sheet updates','Reconciliation','Prepare reports','Investigate','Finance review','Approval work','Engineering'];
const other=['Monthly AI bill ($)','Providers','Accounts','Departments','Staff involved','Labour ($/hour)',
 'Existing tools ($/mo)','Tools retired ($/mo)','Setup (hours)','Training (hours)','Spread setup over (months)',
 'Ongoing admin (min)','False reviews','Repeat reviews','Minutes per extra review','Software ($/mo)',
 'New timely exposure ($)','Committed part ($)','Other unavoidable ($)','Assumed avoided (%)','Disruption ($/mo)'];
const models=[
 [[10,15,15,10,10,15,5,0],[10,10,15,10,10,15,5,0],[20000,1,1,1,2,80,0,0,3,1,12,15,1,0,15,50,200,0,0,0,0]],
 [[90,120,180,90,90,60,30,30],[45,45,120,60,90,60,30,45],[200000,3,6,4,5,120,200,0,12,6,12,45,2,1,20,200,12000,8000,1000,0,0]],
 [[180,240,360,240,300,240,90,180],[60,120,240,120,240,210,90,210],[2000000,8,24,12,14,140,800,0,60,24,12,150,5,5,30,800,40000,40000,0,0,0]]
];
const freshModel=i=>models[i].map(row=>[...row]);
function compute([current,remaining,vars]){
 const [bill,,,,,rate,tools,retired,setup,training,months,admin,extra,repeats,mins,price,total,fixed,otherLocked,percent,disruption]=vars;
 if(![...current,...remaining,...vars].every(n=>integer(n,10000000)) ||
    ![...current,...remaining,rate,setup,training,admin,extra,repeats,mins].every(n=>n<=10000) ||
    extra>1000 || repeats>1000 || months<1 || months>60 || retired>tools || fixed+otherLocked>total || total>bill || percent>100)
    return null;
 const sum=x=>x.reduce((a,b)=>a+b,0);
 const before=sum(current),after=sum(remaining);
 const gone=sum(current.map((n,i)=>Math.max(0,n-remaining[i])));
 const added=after-before+gone+admin+(extra+repeats)*mins;
 const setupTime=(setup+training)*60;
 const labour=(gone-added)*rate;
 const pool=total-fixed-otherLocked;
 const net=labour+(retired-disruption)*60;
 // Denominator 60*months*100. Each operand remains within safe integer limits.
 const d=60*months*100;
 const room=(net*months-setupTime*rate)*100;
 const conditional=room+pool*percent*60*months;
 const steady=net-price*60;
 const setupCost=setupTime*rate;
 const required=(added*rate+(price+disruption-retired)*60)*months+setupCost;
 // Sensitivities scale only gross removal. Retained and added work still cost money.
 const scenario=(grossPct,setupPct)=>
   (steady*100+gone*rate*(grossPct-100))*months-setupCost*setupPct;
 return {annual:steady*12-setupCost,
   breakEven:required<=0?0:rate===0?null:Math.ceil(required/(months*rate)),
   payback:steady<=0?null:Math.ceil(setupCost/steady),
   cautious:scenario(50,150),central:scenario(100,100),
   upside:scenario(100,50),half:scenario(50,100),overrun:scenario(100,150),
   bill,before,after,gone,added,labour,tools,retired,rate,pool,percent,room,d,conditional,
   net:conditional-price*d,first:net-(price*60)-setupTime*rate,steady};
}
function currency(n,d=1){
 // Cents round half up with integer division.
 const a=BigInt(Math.abs(n)),b=BigInt(d);
 const cents=(a*200n+b)/(2n*b);
 const part=cents%100n;
 return (n<0?'−':'')+'$'+(cents/100n).toLocaleString('en-US')+(part?'.'+String(part).padStart(2,'0'):'');
}
function scenarioText(model){
 const c=compute(model);
 if(!c)return '<p>Check the highlighted limits. Enter nonnegative whole numbers. Retired tools cannot exceed existing tools. Locked amounts must fit inside exposure, and exposure inside the monthly bill.</p>';
 const {d,rate}=c;
 return '<div class="flag"><h2>'+currency(c.net,d)+' per month</h2><p>Hypothetical net value after price and setup allocation. No measured savings.</p></div>'+
  line('Annual AI bill',currency(c.bill*12))+line('Current labour and tools',currency(c.before*rate+c.tools*60,60))+
  line('Work removed',c.gone+' min · '+currency(c.gone*rate,60))+
  line('Existing work retained',(c.before-c.gone)+' min')+line('New work',c.added+' min · '+currency(c.added*rate,60))+
  line('Net monthly labour benefit',currency(c.labour,60))+line('Available exposure ceiling',currency(c.pool))+
  line('Assumed avoided cost',currency(c.pool*c.percent,100))+
  line('Fee ceiling from operations',currency(Math.max(0,c.room),d))+
  line('Fee ceiling with assumed intervention',currency(Math.max(0,c.conditional),d))+
  line('First month · full setup¹',currency(c.first,60))+line('After setup · monthly¹',currency(c.steady,60))+
  line('Year one · full setup¹',currency(c.annual,60))+
  line('Whole months to payback¹',c.payback===null?'No positive run rate':c.payback)+
  line('Gross minutes needed per month¹',c.breakEven===null?'No labour offset':c.breakEven)+
  '<h3>Monthly sensitivity¹</h3><p>Gross time removed / implementation cost, relative to your inputs. All other costs stay fixed.</p>'+
  line('Conservative · 50% / 150%',currency(c.cautious,d))+
  line('Central · 100% / 100%',currency(c.central,d))+
  line('Optimistic · 100% / 50%',currency(c.upside,d))+
  line('Half the removal only',currency(c.half,d))+
  line('Setup overrun only',currency(c.overrun,d))+
  '<p><small>¹ All marked measures exclude assumed avoided expenditure. Zero fee ceiling can mean the workflow loses money even at no fee.</small></p>';
}
