// Inside a disposable worker. No filesystem, URLs, parser selection or callbacks
// from a document. Return bytes or syntax events, never financial results.
self.billingInflate = (input, limit, gzip) => {
  if (!Number.isSafeInteger(limit) || limit < 0 || limit > 8000000) throw Error();
  const stream = new pako.ZStream();
  if (pako.zlibInflateInit2(stream, gzip ? 31 : -15) !== pako.Z_OK) throw Error();
  try {
    stream.input = input.toJs();
    stream.avail_in = stream.input.length;
    stream.output = new Uint8Array(limit + 1);
    stream.avail_out = stream.output.length;
    // Low-level finish stops at the first member. No automatic concatenation,
    // padding, partial input or dynamically growing output buffer.
    const status = pako.zlibInflate(stream, pako.Z_FINISH);
    if (status !== pako.Z_STREAM_END || stream.avail_in || stream.total_out > limit) throw Error();
    return stream.output.subarray(0, stream.total_out);
  } finally {
    pako.zlibInflateEnd(stream);
  }
};

self.billingXML = text => {
  const events = [];
  let depth = 0, remaining = 8000000;
  const charge = cost => { if ((remaining -= cost) < 0) throw Error(); };
  function name({uri, local}) {
    if (uri.length > 256 || uri.includes('}')) throw Error();
    charge(64 + uri.length + local.length);
    return uri ? '{'+uri+'}'+local : local;
  }
  const parser = new SaxesParser({xmlns:true, defaultXMLVersion:'1.0', forceXMLVersion:true});
  parser.on('doctype', () => { throw Error(); });
  parser.on('xmldecl', declaration => { if (declaration.version !== '1.0') throw Error(); });
  parser.on('opentag', tag => {
    const attrs = Object.values(tag.attributes);
    if (++depth > 40 || attrs.length > 128) throw Error();
    const pairs = [];
    for (const attr of attrs) {
      charge(64 + attr.value.length);
      if (attr.uri === 'http://www.w3.org/2000/xmlns/') {
        if (attr.value.length > 256) throw Error();
      } else pairs.push([name(attr), attr.value]);
    }
    events.push([name(tag), pairs]);
  });
  parser.on('text', value => {
    charge(32 + value.length);
    if (depth) events.push(value);
  });
  parser.on('closetag', () => { depth--; events.push(null); });
  parser.write(text).close();
  return JSON.stringify(events);
};
