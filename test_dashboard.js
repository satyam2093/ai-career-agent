import {test} from 'node:test';
import assert from 'node:assert/strict';
import {PaidListings, paidDashboard} from './frontend/dashboard.js';
const card = {link:'https://internshala.com/internship/detail/python-123',
  title:'Python', stipend:'₹ 10,000 /month', deadline:"11 Jan' 99", company:'Example'};

test('only valid public paid cards survive, through the closing day in India', () => {
  const before = Date.parse('2027-01-11T18:29:59Z');
  const current = {...card, deadline:"11 Jan' 27", resume:'private', shared_terms:['sql']};
  const items = [current, current, {...card, link:'javascript:alert(1)'},
    {...card, link:card.link+'-x', stipend:'Unpaid'}, {...card, link:card.link+'-y', deadline:'Unknown'}];
  const matches = PaidListings.select(items, before);
  assert.equal(matches.length, 1);
  assert.equal(matches[0].resume, undefined);
  assert.equal(matches[0].shared_terms, undefined);
  assert.deepEqual(PaidListings.select(items, before + 1000), []);
  assert.equal(PaidListings.read({getItem:()=>'{broken'}, before), null);
  assert.equal(PaidListings.read({getItem:()=>JSON.stringify({at:before, jobs:[card]})},before+86400000),null);
});

test('cards render synchronously without Render, survive failure and refresh after recovery', async () => {
  const elements = {};
  const node = () => ({children:[], append(...items){this.children.push(...items)},
    replaceChildren(...items){this.children=items}, setAttribute(){}});
  global.document = {querySelector:()=>null,createElement:node,getElementById:id=>elements[id]??=node()};
  const store = new Map();
  global.window = {addEventListener(){},localStorage:{setItem:(k,v)=>store.set(k,v),getItem:k=>store.get(k),removeItem:k=>store.delete(k)}};
  store.set(PaidListings.key, JSON.stringify({at:Date.now(), jobs:[card]}));
  const dashboard = paidDashboard('', ()=>'test-session');
  const list = elements['quick-list'];
  assert.equal(list.children[0].href,card.link);
  global.fetch = async()=>{throw Error('Render offline')};
  await dashboard.refresh();
  assert.equal(list.children[0].href,card.link);
  assert.match(elements['quick-note'].textContent,/unavailable/);
  let finish;
  global.fetch = ()=>new Promise(resolve=>{finish=resolve});
  const pending = dashboard.refresh();
  assert.equal(list.children[0].href,card.link);
  finish({ok:true,json:async()=>({jobs:[{...card,link:card.link+'-new'}]})});
  await pending;
  assert.equal(list.children[0].href,card.link+'-new');
  const late = dashboard.refresh();
  dashboard.reset();
  finish({ok:true,json:async()=>({jobs:[card]})});
  await late;
  assert.equal(store.size,0);
  assert.equal(list.children.length,0);
});
