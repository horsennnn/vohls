const fs = require('node:fs'), crypto = require('node:crypto'), zlib = require('node:zlib');
const bytes = s => Buffer.from(s, 'base64');
function encrypt(key, plain) {
  const nonce = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm',key,nonce);
  return Buffer.concat([nonce,c.update(plain),c.final(),c.getAuthTag()]).toString('base64');
}
function decrypt(key, value) {
  const b = bytes(value);
  const c = crypto.createDecipheriv('aes-256-gcm',key,b.subarray(0,12));
  c.setAuthTag(b.subarray(-16));
  return Buffer.concat([c.update(b.subarray(12,-16)),c.final()]);
}
// Separate recovery key for the next scheduled run, scoped to this feed.
function recoveryKey() {
  if (!process.env.ESPN_S2) throw Error('Missing refresh secret');
  return crypto.hkdfSync('sha256',process.env.ESPN_S2,'horsennnn/vohls','snapshot recovery v1',32);
}
const [mode,input,output] = process.argv.slice(2);
const data = fs.readFileSync(input);
if (mode === 'seal' || mode === 'seed') {
  const key = crypto.randomBytes(32);
  const reader = crypto.publicEncrypt({key:fs.readFileSync('reader.pem'),oaepHash:'sha256'},key);
  const doc = {reader:reader.toString('base64'),body:encrypt(key,zlib.gzipSync(data))};
  if (mode === 'seal') doc.resume = encrypt(recoveryKey(),key);
  fs.writeFileSync(output,JSON.stringify(doc));
} else if (mode === 'open') {
  const doc = JSON.parse(data);
  fs.writeFileSync(output,zlib.gunzipSync(decrypt(decrypt(recoveryKey(),doc.resume),doc.body)));
} else throw Error('Invalid command');
