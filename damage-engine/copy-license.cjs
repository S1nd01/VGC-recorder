const fs = require('node:fs');
const path = require('node:path');
const dir = path.join(__dirname,'node_modules','@smogon','calc');
const license = fs.readdirSync(dir).find(n => /^licen[cs]e(?:\.|$)/i.test(n));
if (!license) throw new Error('Smogon license missing');
fs.copyFileSync(path.join(dir,license),path.join(__dirname,'dist','SMOGON-LICENSE.txt'));
