'use strict';
const assert = require('node:assert/strict');
require('../extension/policy.js');
require('../extension/geo.js');
const {exact} = FWGeo;
const cases = [
  ['Portland','Oregon','USA',['Portland, OR, USA','Portland, Oregon, United States'], ['Portland','Portland, ME, US','South Portland, Oregon, USA','Portland, OR, Canada']],
  ['Franklin','Massachusetts','US',['Franklin, MA','Franklin, Massachusetts, US'],['Franklin, TN','Franklin, Franklin, MA','Franklin County, MA']],
  ['London','Ontario','Canada',['London, Ontario, Canada'],['London, England, United Kingdom','London, UK']],
  ['Dublin','Leinster','Ireland',['Dublin, Leinster, Ireland'],['Dublin, OH, US','Dublin, California']],
  ['Boston','MA','United States',['Boston, Massachusetts, United States','Boston, MA, USA'],['Boston, England, United Kingdom','Boston, NY, USA','Boston, MA, US Virgin Islands']]
];
let checked=0;
for(const [city,state,country,yes,no] of cases){
  const profile={city,state,country};
  for(const label of yes){
    assert.equal(exact(label,profile),true,label);
    assert.equal(exact(label,{...profile,state:''}),false,label+' without region');
    checked+=2;
  }
  for(const label of no){
    assert.equal(exact(label,profile),false,label);
    checked++;
  }
}
console.log('PASS',checked,'geographic label decisions and missing region checks');
