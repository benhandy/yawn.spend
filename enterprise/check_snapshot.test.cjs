const assert = require('node:assert/strict');
const check = require('./check_snapshot.cjs');
const stamp = '2026-12-24T01:36:12.252Z';
const row = {created:stamp,action:'import.queued'};
const sample = {workspace:1,generated_at:stamp,reviewer_seats:1,pending_invitations:0,
  saved_periods:2,import_records:4,truncated:false,events:[row]};
const encode = changes => JSON.stringify({...sample,...changes});
assert.deepEqual(check(encode({})),sample);
check(encode({generated_at:'2026-12-24T01:36:12Z'}));
for (const action of ['12.25',stamp,'Pine','@','P101','P201','Studio','actor']) {
  assert.throws(()=>check(encode({events:[{...row,action}]})));
}
assert.throws(()=>check(encode({import_records:12.25})));
assert.throws(()=>check(encode({generated_at:'12.25'})));
assert.throws(()=>check(encode({events:[{...row,created:stamp+'12.25'}]})));
assert.throws(()=>check(encode({extra:stamp})));
assert.throws(()=>check(encode({}).replace('import.queued','Pine'.replace('P','\\u0050'))));
