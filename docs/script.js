const SITE_CONFIG = {
  clinicalOS: "https://fee4jau.streamlit.app",
  hemoScan: "https://efhd4qs.streamlit.app",
  whatsapp: "", // International business number, digits only. Empty opens recipient selection.
};

const el = id => document.getElementById(id);
el("clinic").href = SITE_CONFIG.clinicalOS;
el("hemo").href = SITE_CONFIG.hemoScan;
const steps = [
 ["Intake","QR / WhatsApp","Scan a public form. Reception can open a confirmation draft after verifying consent. No automatic messages."],
 ["ClinicalOS","Clinic spine · v2.5","One database per clinic. Staff select the appointment and copy a pseudonymous patient and visit code."],
 ["HemoScan","Microscopy · v1.2","A preliminary DiagnosticReport carries five measurements back to the visit. A qualified reader must verify the field."],
 ["Neuro-Alert","RAKSHA · Coming in Module 3","The prototype exports Flag and Observation files to the same desk. There is no live overnight monitoring or automatic dispatch."],
 ["Research","Quantum Lab · local simulation","A separate approved export removes direct identifiers. Pseudonyms are still sensitive. The classifier benchmark uses artificial outcomes."]
];
function selectStep(i){
 const [title,status,body]=steps[i];
 el("title").textContent=title;
 el("state").textContent=status;
 el("description").textContent=body;
 [...el("nodes").children].forEach((b,j)=>b.setAttribute("aria-pressed",String(i===j)));
}
steps.forEach(([name],i)=>{
 const b=document.createElement("button");
 b.textContent="0"+(i+1)+"  "+name;
 b.onclick=()=>selectStep(i);
 el("nodes").append(b);
});
selectStep(1);
const rupees = value => value.toLocaleString("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:0});
function calculate(){
 const [patients,missed,claims]=["patients","missed","pending"].map(id=>Number(el(id).value));
 const gain=missed*26*.2*250;
 const outputs={pv:patients,mv:missed,cv:rupees(claims),net:rupees(gain-999),hours:(patients*26*1.5/60).toFixed(1)+" h",gain:rupees(gain),months:gain?(25000/gain).toFixed(1)+" mo":"No payback",cash:rupees(.1*claims)};
 for(const [id,v] of Object.entries(outputs))el(id).textContent=v;
}
document.querySelectorAll("input[type=range]").forEach(input=>input.oninput=calculate);
calculate();
const english=[el("offer").textContent,el("pitch").textContent];
const telugu=["మూడు క్లినిక్‌లకు 14 రోజుల ఉచిత ట్రయల్","నమూనా వివరాలతో QR బుకింగ్, పెండింగ్ క్లెయిమ్‌లను పరీక్షించండి. రిసెప్షన్‌లో ఆదా అయిన సమయం, జవాబు ఇవ్వని కాల్స్, 45 రోజులు దాటిన క్లెయిమ్‌లను పోల్చండి. ఫలితాలు చూసి కొనసాగించాలా అని నిర్ణయించుకోండి."];
for(const id of ["en","te"])el(id).onclick=()=>{
 el("copy").lang=id;
 [el("offer").textContent,el("pitch").textContent]=id==="te"?telugu:english;
 for(const key of ["en","te"])el(key).setAttribute("aria-pressed",String(key===id));
};
const phone=SITE_CONFIG.whatsapp.trim();
if(!phone)el("hint").textContent="Choose a recipient in WhatsApp. Leave out patient data.";
el("request").onsubmit=e=>{
 e.preventDefault();
 const f=new FormData(e.target), modules=f.getAll("module");
 const name=f.get("clinic").trim(),city=f.get("city").trim();
 if(!modules.length||!name||!city){el("hint").textContent="Add a clinic, city and at least one module.";return;}
 if(phone&&!/^[1-9][0-9]{6,14}$/.test(phone)){el("hint").textContent="Check the business number in SITE_CONFIG.";return;}
 const msg="Please arrange a pilot demo for "+name+" in "+city+". Modules: "+modules.join(", ")+".";
 window.open("https://wa.me/"+phone+"?text="+encodeURIComponent(msg),"_blank","noopener,noreferrer");
};
if("IntersectionObserver" in window&&!matchMedia("(prefers-reduced-motion: reduce)").matches){
 const observer=new IntersectionObserver(entries=>entries.forEach(e=>{if(e.isIntersecting){e.target.classList.add("enter");observer.unobserve(e.target);}}));
 document.querySelectorAll("section[id]").forEach(s=>observer.observe(s));
}
