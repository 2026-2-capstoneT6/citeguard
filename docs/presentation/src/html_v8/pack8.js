// html/out8 의 장별 이미지와 notes.json 을 PPTX 로 묶는다 (장마다 발표자 노트 포함).
const fs=require("fs"),path=require("path"),pptxgen=require("pptxgenjs");
const OUT=path.join(__dirname,"html/out8");
const notes=JSON.parse(fs.readFileSync(path.join(OUT,"notes.json"),"utf8"));
const pres=new pptxgen(); pres.layout="LAYOUT_WIDE"; pres.title="CiteGuard 최종 발표"; pres.author="CiteGuard Team 6";
notes.forEach((n,i)=>{const s=pres.addSlide(); s.background={color:"0A0F1C"}; s.addImage({path:path.join(OUT,"s"+String(i+1).padStart(2,"0")+".png"),x:0,y:0,w:13.333,h:7.5,altText:"슬라이드 "+(i+1)}); if(n) s.addNotes(n);});
pres.writeFile({fileName:process.argv[2]}).then(()=>console.log("wrote",process.argv[2],notes.length));
