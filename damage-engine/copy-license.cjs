const fs = require('node:fs');
const path = require('node:path');
const dir = path.join(__dirname,'node_modules','@smogon','calc');
const license = fs.readdirSync(dir).find(n => /^licen[cs]e(?:\.|$)/i.test(n));
// npm may omit the repository-level MIT license. Preserve the upstream copy.
// Source: https://github.com/smogon/damage-calc/blob/master/LICENSE
const source = license ? path.join(dir,license) : path.join(__dirname,'licenses','SMOGON-LICENSE.txt');
if (!fs.existsSync(source)) throw new Error('Smogon license missing');
const dest = path.join(__dirname,'dist');
fs.mkdirSync(dest,{recursive:true});
fs.copyFileSync(source,path.join(dest,'SMOGON-LICENSE.txt'));
console.log('Smogon MIT license copied');
