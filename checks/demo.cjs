// Die lokale Demo mit einem minimalen DOM-Modell durchlaufen.
const fs=require("fs"), assert=require("node:assert/strict"), vm=require("vm"),src=fs.readFileSync(require('node:path').join(__dirname, '../demo/rechnungen-pruefen.html'),'utf-8');
class Element {
  constructor(type){this.type=type;this.children=[];this.textContent='';}
  append(...children){this.children.push(...children)}
  replaceChildren(...children){this.children=children}
  addEventListener(name,fn){this[name]=fn}
  setAttribute(name,val){this[name]=val}
}
const ids={};
for(const m of src.matchAll(/<(\w+)[^>]*\sid="([^"]+)"/g)) ids[m[2]]=new Element(m[1]);
const root=ids['rechnung-szenarien'];
root.querySelector=s=>ids[s.slice(1)];
root.querySelectorAll=s=>Object.values(ids).filter(x=>x.type===s);
const [cases,refs] = Array.from(src.matchAll(/<select[^>]*>([\s\S]*?)<\/select>/g), m=>Array.from(m[1].matchAll(/value="([^"]+)"/g),v=>v[1]));
assert.equal(cases.length, 8);
assert.equal(refs.length, 2);
const [cs,rs]=root.querySelectorAll('select');
cs.value=cases[0];rs.value=refs[0];
const document={getElementById:s=>ids[s],createElement:t=>new Element(t)};
vm.runInNewContext(src.split('<script>')[1].split('</script>')[0],{document});
for(const k of cases){
  cs.value=k;cs.change();
  for(const key of refs){
    rs.value=key; rs.change();
    const rows=ids['rs-body'].children;
    assert.equal(rows.length,7);
    const states=rows.map(tr=>tr.children[1].children[0].children[0].textContent).join('');
    assert(ids['rs-action'].textContent.length>10);
    assert(ids['rs-facts'].textContent.length>10);
    assert.equal(states.length,7);
    if(k==='look') assert.equal(states.includes('✕'),key==='known');
    if(k==='erp'&&key==='known') assert.equal(states,'✓✓✓✓✓✓✓');
    if(k==='mail') assert.equal(states[3],'✕');
    if(k==='copy') assert.equal(states[6],'✕');
    if(k==='xml') assert.equal(states[2],'✕');
    if(k==='amount') assert.equal(states[2],'✕');
    if(k==='bank') assert.equal(states[4],'?');
    if(k==='remove') assert.equal(states[2],'?');
    console.log(k,key,states);
  }
}
