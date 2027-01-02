// Only canonical, padded base64 from the sealed build. Older Safari needs
// atob. Limit its temporary binary string to 48 KiB, even for the Wasm asset.
function decodeBytes(text) {
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
  const padding = text.endsWith('==') ? 2 : text.endsWith('=') ? 1 : 0;
  const bytes = new Uint8Array(text.length / 4 * 3 - padding);
  const chunk = 65536; // a whole number of four-character groups
  for (let offset=0, next=0; offset<text.length; offset+=chunk) {
    const binary = atob(text.slice(offset,offset+chunk));
    for (let i=0; i<binary.length; ++i) bytes[next++] = binary.charCodeAt(i);
  }
  return bytes;
}
