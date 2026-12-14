// Node.js，无浏览器的交互逻辑测试，不替代浏览器排版验收。
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict')
const html=fs.readFileSync('output/报价复核演示.html','utf8')
class Element{
 constructor(){this.children=[];this.value='';this.style={}}
 setAttribute(k,v){this[k]=v}
 append(...xs){this.children.push(...xs)}
 appendChild(x){this.append(x)}
 insertRow(){let t=new Element();this.append(t);return t}
 insertCell(){return this.insertRow()}
 replaceChildren(){this.children=[]}
}
const els={}
for(const tag of html.matchAll(/id="(\w+)"/g))els[tag[1]]=new Element()
els.d.textContent=html.split('application/json">')[1].split('</script>')[0]
els.k.value='5';els.rate.value='97.59'
const document={getElementById:id=>els[id],createElement:()=>new Element()}
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document})
assert.equal(els.lines.children.length,31)
assert.match(els.action.textContent,/1,939,469.15/)
els.bad.onclick()
assert.equal(els.lines.children.length,2)
assert.match(els.message.textContent,/第 5 行漏报，第 14 行单价超限/)
els.reset.onclick()
els.search.value='控制内壳';els.search.oninput()
assert.equal(els.lines.children.length,2)
for(let k=1;k<=31;k++){els.k.value=k;els.k.oninput();assert.equal(els.count.textContent,k+' 行')}
els.b.onclick()
assert.equal(els.lines.children.length,136)
assert.match(els.rateout.textContent,/438,750.00/)
els.rate.value='100.01';els.rate.oninput();assert.match(els.rateout.textContent,/请输入/)
els.a.onclick()
assert.equal(els.lines.children.length,31)
console.log("页面逻辑测试通过")

