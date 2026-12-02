// Compare explicitly supplied independent scenarios, never joint-turn outcomes.
const fs=require('node:fs');
const {compute}=require('./engine.cjs');
function compare(scenarios){
  if(!Array.isArray(scenarios)||scenarios.length===0||scenarios.length>30) throw Error('Provide 1–30 scenarios');
  return scenarios.map((scenario,index)=>{
    try {return {index,move:scenario.move,result:compute(scenario)};}
    catch(e){return {index,error:String(e.message||e)};}
  });
}
module.exports={compare};
if(require.main===module){
  if(process.argv.length!==3) throw Error('Usage: node damage-engine/compare.cjs scenarios.json');
  console.log(JSON.stringify({conditional:true,results:compare(JSON.parse(fs.readFileSync(process.argv[2],'utf8')))},null,2));
}
