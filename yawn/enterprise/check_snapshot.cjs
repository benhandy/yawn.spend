// Test oracle for the disposable duplicate-charge journey only.
const assert = require('node:assert/strict');

function timestamp(value) {
  assert.equal(typeof value,'string');
  const canonical = new Date(value).toISOString();
  assert(value===canonical || value===canonical.replace(/\.000Z$/,'Z'));
}

module.exports = function snapshot(text) {
  const data = JSON.parse(text);
  assert.deepEqual(Object.keys(data).sort(), [
    'events','generated_at','import_records','pending_invitations','reviewer_seats',
    'saved_periods','truncated','workspace'
  ]);
  timestamp(data.generated_at);
  assert(Array.isArray(data.events));
  for (const event of data.events) {
    assert.deepEqual(Object.keys(event).sort(),['action','created']);
    timestamp(event.created);
    assert.equal(typeof event.action,'string');
  }
  // Scan raw and decoded representations, including values with JSON escapes.
  // The fixture amount 12.25 also occurs in valid seconds such as 12.252Z.
  const clock = /("(?:generated_at|created)"\s*:\s*")\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z"/g;
  for (const raw of [text,JSON.stringify(data)]) {
    assert.doesNotMatch(raw.replace(clock,'$1UTC"'),/Pine|@|12\.25|P101|P201|Studio|actor/);
  }
  return data;
};
