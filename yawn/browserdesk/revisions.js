// Compare only worker-accepted USD invoices on the same immutable export.
// Match evidence.ingest's integer trillionths without converting money to Number.
function invoiceUnits(text) {
  if (!/^-?\d+(?:\.\d{1,12})?$/.test(text)) throw new Error('Invalid invoice precision');
  const [whole,fraction=''] = text.split('.');
  return BigInt(whole+fraction.padEnd(12,'0'));
}
function invoiceDecimal(units) {
  const digits = (units<0n ? -units : units).toString().padStart(13,'0');
  const fraction = digits.slice(-12).replace(/0+$/,'');
  return (units<0n?'-':'')+digits.slice(0,-12)+(fraction?'.'+fraction:'');
}
function compareInvoices(previous,current) {
  if (previous.cost!==current.cost) return null;
  const rows = ['before','tax','total','delta'].map(key=>({
    prior:previous[key],current:current[key],
    change:invoiceDecimal(invoiceUnits(current[key])-invoiceUnits(previous[key]))
  }));
  const from = invoiceUnits(previous.delta), to = invoiceUnits(current.delta);
  const magnitude = x=>x<0n?-x:x;
  const sizeChange = magnitude(to)-magnitude(from);
  const directionChanged = (from<0n && to>0n) || (from>0n && to<0n);
  const outcome = from===to ? 'unchanged' : to===0n ? 'resolved' : from===0n ? 'new' :
    sizeChange<0n ? 'narrowed' : sizeChange>0n ? 'widened' : 'equal';
  // No request, raw file, previous comparison or stable provider ID in this snapshot.
  return {baseline:previous.check,rows,outcome,directionChanged,
    sizeChange:invoiceDecimal(sizeChange)};
}
