const form=document.querySelector('form'), output=document.querySelector('pre');
const fmt=n=>n.toLocaleString(document.documentElement.lang,{maximumFractionDigits:2});
const esc=s=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#x27;");
function calculate(a,b,c,d,e){
 switch(form.id){
 case 'abg': {
   const acid=a<7.35, alk=a>7.45, metabolic=acid&&c<22;
   let patterns=[];
   if(metabolic) patterns.push(t[17]);
   if(alk&&c>26) patterns.push(t[18]);
   if(acid&&b>45) patterns.push(t[19]);
   if(alk&&b<35) patterns.push(t[20]);
   const expected=1.5*c+8;
   const winter=metabolic?'Winter PaCO₂ '+fmt(expected-2)+' – '+fmt(expected+2)+' mmHg · '+t[b>expected+2?22:b<expected-2?23:16]: 'Winter —';
   const normal=!acid&&!alk&&b>=35&&b<=45&&c>=22&&c<=26;
   return ['1  '+t[acid?14:alk?15:16],'2  '+(patterns.join(' + ')||t[normal?16:21]),'3  '+winter].join('\n');
 }
 case 'egfr': {
   const female=c==='F', ratio=d/(female?.7:.9);
   const g=142*Math.min(1,ratio)**(female?-.241:-.302)*Math.max(1,ratio)**-1.2*.9938**a*(female?1.012:1);
   return 'eGFR  '+fmt(g)+' mL/min/1.73 m²\nCrCl  '+fmt((140-a)*b/(72*d)*(female?.85:1))+' mL/min';
 }
 case 'bmi': {
   const rest=10*b+6.25*d-5*a+(c==='F'?-161:5);
   if(rest<=0) throw Error();
   return 'BMI  '+fmt(b/(d/100)**2)+' kg/m²\nBMR ≈ '+fmt(rest)+' kcal/d\n'+t[36]+' ≈ '+fmt(rest*e)+' kcal/d';
 }
 case 'payout':
   return 'USD −'+fmt(a*c/100)+'\n'+t[44]+' ₹'+fmt(a*(1-c/100)*b*(1-d/100)-e);
 case 'emi': {
   const r=b/1200,s=e/1200, emi=r?a*r/-Math.expm1(-c*Math.log1p(r)):a/c;
   return 'EMI ₹'+fmt(emi)+'\n'+t[52]+' ₹'+fmt(emi*c-a)+'\nSIP ₹'+fmt(s?d*Math.expm1(c*Math.log1p(s))/s:d*c);
 }
 case 'gst':
   return 'GST ₹'+fmt(b*c/100)+'\n'+t[57]+' ₹'+fmt(b*(1+c/100))+'\n'+t[58]+' ₹'+fmt(b-a)+'\n'+t[59]+' '+fmt(100*(b-a)/b)+'%';
 case 'json':
   return JSON.stringify(JSON.parse(a),null,2);
 case 'counter': {
   const length=Array.from(a).length;
   const words=Array.from(new Intl.Segmenter(document.documentElement.lang,{granularity:'word'}).segment(a)).filter(x=>x.isWordLike).length;
   return t[65]+' '+words+'\n'+t[66]+' '+length+'\nTokens ≈ '+Math.ceil(length/4)+'\n'+t[67]+' ≈ '+fmt(words/200);
 }
 case 'meta': {
   const url=new URL(c);
   if(!['https:','http:'].includes(url.protocol)||url.username||url.password) throw Error();
   const schema={'@context':'https://schema.org','@type':'WebPage',name:a,description:b,url:url.href};
   return '<title>'+esc(a)+'</title>\n<meta name="description" content="'+esc(b)+'">\n<link rel="canonical" href="'+esc(url.href)+'">\n<script type="application/ld+json">'+JSON.stringify(schema).replaceAll('<','\\u003c')+'</'+ 'script>';
 }
 case 'entropy': {
   const counts=new Map(), n=Array.from(a).length;
   for(const ch of a) counts.set(ch,(counts.get(ch)||0)+1);
   let h=0;
   for(const count of counts.values()) h-=count/n*Math.log2(count/n);
   const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
   const key=Array.from(crypto.getRandomValues(new Uint8Array(b)),x=>alphabet[x&63]).join('');
   return 'H ≈ '+fmt(h)+' bit/char\n'+6*b+' bits\n'+key;
 }
 }
}
form.onsubmit=event=>{
 event.preventDefault();
 try{
   const values=Array.from(form.querySelectorAll('input,textarea,select'),el=>el.type==='number'?el.valueAsNumber:el.value);
   output.textContent=calculate(...values);
 }catch{output.textContent=t[4]}
};
form.onreset=form.oninput=()=>{output.textContent=''};
document.querySelector('#copy').onclick=async()=>{
 try{await navigator.clipboard.writeText(output.textContent)}
 catch{window.getSelection().selectAllChildren(output)}
};
