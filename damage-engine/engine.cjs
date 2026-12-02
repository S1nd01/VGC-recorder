const { Generations, Pokemon, Move, Field, calculate } = require('@smogon/calc');
const keys = ['hp','atk','def','spa','spd','spe'];
const id = s => String(s).toLowerCase().replace(/[^a-z0-9]/g,'');
function assert(condition, message) { if (!condition) throw new Error(message); }
function generation() {
  const gen = Generations.get(0);
  const a = new Pokemon(gen,'Garchomp',{level:50,nature:'Serious',evs:{atk:32}});
  assert(gen.num === 0 && a.rawStats.atk === 182 && a.maxHP() === 183,
    'Champions SP mechanics not available in bundled engine');
  return gen;
}
function makePokemon(gen,s) {
  assert(s && typeof s.name==='string' && gen.species.get(id(s.name)), 'Unknown species; use English calculator name');
  assert(s.sp && keys.every(k=>Number.isInteger(s.sp[k]) && s.sp[k]>=0 && s.sp[k]<=32)
    && keys.reduce((n,k)=>n+s.sp[k],0)<=66, 'SP: six integers 0–32, sum ≤66');
  assert(typeof s.nature==='string' && gen.natures.get(id(s.nature)), 'Nature required');
  assert(typeof s.ability==='string' && gen.abilities.get(id(s.ability)), 'Explicit valid ability required');
  assert(typeof s.item==='string' && (s.item==='' || gen.items.get(id(s.item))), 'Explicit item or empty string required');
  const boosts=s.boosts||{};
  assert(Object.keys(boosts).every(k=>keys.includes(k)&&k!=='hp'&&Number.isInteger(boosts[k])&&Math.abs(boosts[k])<=6),'Invalid boosts');
  assert(['','brn','par','slp','frz','psn','tox'].includes(s.status||''),'Invalid status');
  assert(s.curHP===undefined || Number.isInteger(s.curHP)&&s.curHP>0,'Current HP must be positive integer');
  const p = new Pokemon(gen,s.name,{level:50,evs:s.sp,nature:s.nature,ability:s.ability,item:s.item||undefined,
    boosts,status:s.status||'',abilityOn:!!s.abilityOn,curHP:s.curHP});
  assert(s.curHP===undefined||s.curHP<=p.maxHP(),'Current HP exceeds maximum');
  return p;
}
function compute(s) {
  const gen=generation();
  const a=makePokemon(gen,s.attacker), d=makePokemon(gen,s.defender);
  assert(typeof s.move==='string'&&gen.moves.get(id(s.move)), 'Unknown move; use English calculator name');
  assert(typeof s.crit==='boolean','Explicit critical-hit assumption required');
  const field=s.field||{};
  assert(field.gameType==='Doubles','Only Doubles supported');
  const move=new Move(gen,s.move,{isCrit:s.crit,...(s.hits===undefined?{}:{hits:s.hits})});
  if(s.hits!==undefined) assert(Number.isInteger(s.hits)&&s.hits>=1&&s.hits<=10,'Invalid hit count');
  const result=calculate(gen,a,d,move,new Field(field));
  const [min,max]=result.range();
  assert(Number.isFinite(min)&&Number.isFinite(max)&&min>=0&&max>=min,'No numeric damage range');
  const hp=d.maxHP(), current=d.curHP(), raw=result.damage;
  let chance=null;
  if (typeof raw==='number' && move.hits===1) chance=raw>=current?100:0;
  else if (Array.isArray(raw)&&raw.length===16&&raw.every(Number.isFinite)&&move.hits===1)
    chance=100*raw.filter(x=>x>=current).length/raw.length;
  const before=s.observedBeforeHP, after=s.observedAfterHP;
  let observed=null;
  if(before!==undefined||after!==undefined) {
    assert(Number.isInteger(before)&&Number.isInteger(after)&&before>0&&before<=hp&&after>=0&&after<=before,'Observed HP must be absolute and valid');
    const lost=before-after;
    observed={before,after,lost,compatible:after===0?max>=lost:lost>=min&&lost<=max};
  }
  return {engine:'@smogon/calc 0.12.0',generation:0,conditional:true,min,max,minPercent:100*min/hp,maxPercent:100*max/hp,
    defenderMaxHP:hp,defenderCurrentHP:current,oneHitKOChancePercent:chance,observed,
    note:'Conditional on scenario; KO chance only simple damage rolls, excludes accuracy and other actions.'};
}
module.exports={compute,generation};
