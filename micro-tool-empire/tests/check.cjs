const fs=require("node:fs"),assert=require("node:assert/strict"),vm=require("node:vm");
for(const file of fs.readdirSync("docs/tools")){
 const html=fs.readFileSync("docs/tools/"+file,"utf8");
 const form={id:file.split(/[.-]/)[0]},output={};
 const context=vm.createContext({crypto,URL,document:{documentElement:{lang:html.match(/<html lang="(.*?)"/)[1]},querySelector:s=>s==="form"?form:output}});
 vm.runInContext(html.split("<script>")[1].split("</script>")[0],context);
 const calc=context.calculate;
 switch(form.id){
 case "abg":assert.match(calc(7.28,30,14),/27.*31/);break;
 case "egfr":assert.match(calc(60,72,"M",1),/80 mL/);break;
 case "bmi":assert.match(calc(30,80,"M",200,1.2),/BMI  20/);break;
 case "payout":assert.match(calc(10,80,10,0,20),/700/);break;
 case "emi":assert.match(calc(100,0,10,2,0),/EMI ₹10.*\n.*\nSIP ₹20/);break;
 case "gst":assert.match(calc(75,100,18),/118[\s\S]*25%/);break;
 case "counter":assert.match(calc("తెలుగు భాష"),/ 2\n/);break;
 case "json":assert.throws(()=>calc("{"));assert.equal(calc("[]"),"[]");break;
 case "meta":assert(!calc("</script>","<b>","https://example.org").includes("<b>"));assert.throws(()=>calc("a","b","javascript:1"));break;
 case "entropy":assert.match(calc("abab",32),/^H ≈ 1 bit[\s\S]*[\w-]{32}$/);break;
 default:throw Error(file)
 }
}
