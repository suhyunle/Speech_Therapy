// @ts-nocheck
/* eslint-disable */
/**
 * 조음 애니메이션 코어 — 사용자가 만든 '말소리 거울' 프로토타입(말소리_거울-app.html)의
 * 데이터(혀 모양·소리 목록)와 그리기 코드(옆 단면도 + 정면 입모양)를 그대로 옮긴 것.
 * 바꾼 것: 전역 DOM id 대신 mount() 가 받은 컨테이너 안에서만 찾고, 색 변수는 컨테이너에 범위를 한정.
 * 교육용 모형이다. 실제 혀 위치를 측정한 것이 아니다. (해부학적 정확성은 언어재활사 검토 필요)
 */
let ROOT=null;
/* ---------- data ---------- */
const T={rest:[[92,200],[104,190],[130,182],[172,176],[214,182],[240,204]],alv:[[100,141],[110,148],[132,162],[172,174],[214,182],[240,204]],s:[[100,153],[112,147],[134,158],[172,172],[214,182],[240,204]],r:[[108,139],[116,152],[134,169],[172,178],[214,184],[240,204]],pal:[[93,196],[106,150],[126,133],[166,137],[210,172],[240,200]],vel:[[92,204],[106,198],[130,190],[170,168],[214,132],[242,180]]};
const MARK={bil:[59,177],alv:[104,143],s:[103,150],r:[112,142],pal:[132,130],vel:[217,129],glo:[286,318]};
const PHON={lax:{t:"예사소리",air:1,tense:1,note:"바람 약하게, 목은 편하게"},tense:{t:"된소리",air:0,tense:3,note:"목과 입에 힘을 꽉, 바람은 거의 없이"},asp:{t:"거센소리",air:3,tense:2,note:"바람을 세게 ‘훅’ 내보내요"},son:{t:"울림소리",air:1,tense:1,note:"목이 떨리는 소리예요"}};
const G=[
 {place:"양순음",where:"두 입술",manner:"파열음",tongue:"rest",mark:"bil",nasal:false,stop:true,mouth:{closed:true},
  steps:["두 입술을 가볍게 다물어요.","입 안에 바람을 모아 볼이 살짝 부풀게 해요.","입술을 ‘퐁’ 하고 떼면서 바로 모음을 붙여요."],
  tip:"<b>거울 팁</b> 입술이 닫혔다가 열리는 순간이 보여야 해요. ㅁ과 입모양은 같으니 코로 바람이 나가는지로 구별해요.",
  feel:["손등을 입 앞에 대면 입술이 열릴 때 바람이 ‘톡’ 느껴져요.","ㅍ은 휴지 한 장이 크게 흔들리고, ㅃ은 거의 안 흔들려요."],
  errors:["입술을 덜 닫으면 바람이 새서 ㅎ처럼 들려요.","코로 바람이 새면 ㅁ처럼 들려요(과다비성)."],
  sounds:[{ch:"ㅂ",id:"b",name:"비읍",ipa:"[p]",ph:"lax",syl:["바","보","부","비"],words:["바다","보리","비누"]},
          {ch:"ㅃ",id:"pp",name:"쌍비읍",ipa:"[p͈]",ph:"tense",syl:["빠","뽀","뿌","삐"],words:["빵","뽀뽀","뿌리"]},
          {ch:"ㅍ",id:"p",name:"피읖",ipa:"[pʰ]",ph:"asp",syl:["파","포","푸","피"],words:["파도","포도","피아노"]}]},
 {place:"양순음",where:"두 입술",manner:"비음",tongue:"rest",mark:"bil",nasal:true,stop:false,mouth:{closed:true},
  steps:["두 입술을 가볍게 다물어요.","입은 닫은 채로 코로 ‘음—’ 소리를 길게 내요.","소리를 내면서 입술을 열어 모음을 붙여요: 음—마."],
  tip:"<b>확인 팁</b> 코를 살짝 잡으면 소리가 막혀요. 막히면 제대로 코로 내고 있는 거예요.",
  feel:["콧등이나 콧방울에 손가락을 대면 떨림이 느껴져요.","목에 손을 대도 떨려요. 울림소리예요."],
  errors:["코로 소리가 안 나가면 ㅂ처럼 들려요(과소비성)."],
  sounds:[{ch:"ㅁ",id:"m",name:"미음",ipa:"[m]",ph:"son",syl:["음—","마","모","무","미"],words:["엄마","머리","모자"]}]},
 {place:"치조음",where:"혀끝 · 윗잇몸",manner:"파열음",tongue:"alv",mark:"alv",nasal:false,stop:true,mouth:{open:.35,tip:true},
  steps:["입을 조금 벌리고 혀끝을 윗니 뒤 잇몸에 붙여요.","혀끝으로 바람을 잠깐 막아요.","혀끝을 ‘톡’ 떼면서 모음을 붙여요."],
  tip:"<b>거울 팁</b> 입을 살짝 벌리면 혀끝이 윗니 뒤로 올라가는 게 보여요.",
  feel:["손등에 바람이 짧게 ‘톡’ 닿아요.","ㅌ은 바람이 세고, ㄸ은 거의 없어요."],
  errors:["혀 뒤쪽으로 막으면 ㄱ처럼 들려요(후방화).","혀끝이 이 사이로 나오면 소리가 흐려져요."],
  sounds:[{ch:"ㄷ",id:"d",name:"디귿",ipa:"[t]",ph:"lax",syl:["다","도","두","디"],words:["다리","도토리","두부"]},
          {ch:"ㄸ",id:"tt",name:"쌍디귿",ipa:"[t͈]",ph:"tense",syl:["따","또","뚜","띠"],words:["딸기","떡","또"]},
          {ch:"ㅌ",id:"t",name:"티읕",ipa:"[tʰ]",ph:"asp",syl:["타","토","투","티"],words:["토끼","타조","튜브"]}]},
 {place:"치조음",where:"혀끝 · 윗잇몸",manner:"비음",tongue:"alv",mark:"alv",nasal:true,stop:false,mouth:{open:.35,tip:true},
  steps:["혀끝을 윗잇몸에 붙여요.","혀는 그대로 두고 코로 ‘은—’ 소리를 길게 내요.","혀끝을 떼면서 모음을 붙여요: 은—나."],
  tip:"<b>확인 팁</b> 코를 잡으면 소리가 멈춰요. ㄷ과 혀 위치는 같고, 바람 길만 달라요.",
  feel:["콧방울에 손가락을 대면 떨림이 있어요.","목에 손을 대면 떨려요."],
  errors:["코로 소리가 안 나가면 ㄷ처럼 들려요."],
  sounds:[{ch:"ㄴ",id:"n",name:"니은",ipa:"[n]",ph:"son",syl:["은—","나","노","누","니"],words:["나무","누나","노래"]}]},
 {place:"치조음",where:"혀끝 · 윗잇몸",manner:"마찰음",tongue:"s",mark:"s",nasal:false,stop:false,fric:true,mouth:{open:.12,wide:1.12},
  steps:["이를 살짝 다물고 입꼬리를 옆으로 당겨요(‘이’ 입모양).","혀끝을 윗잇몸 가까이 두되, 닿지 않게 살짝 띄워요.","좁은 틈으로 바람을 가늘게 ‘스—’ 하고 길게 내보내요.","바람이 이어지는 동안 모음을 붙여요: 스—아 → 사."],
  tip:"<b>유도 팁</b> 잘 되는 ㅌ에서 시작해 ‘트—’의 끝을 길게 끌면 ㅅ으로 넘어가기 쉬워요. ‘시’처럼 ㅣ 앞에서 먼저 연습해도 좋아요.",
  feel:["손등을 입 앞 5cm에 대면 가늘고 서늘한 바람이 끊기지 않고 느껴져요.","목에 손을 대면 떨림이 없어요."],
  errors:["혀가 잇몸에 닿아버리면 ㄷ·ㅌ처럼 들려요(파열음화).","혀가 이 사이로 나오면 영어 th처럼 돼요(치간음화).","바람이 옆으로 새면 소리가 젖은 듯 퍼져요(측음화)."],
  sounds:[{ch:"ㅅ",id:"s",name:"시옷",ipa:"[s]",ph:"lax",syl:["스—","사","소","수","시"],words:["사과","소리","수박","시계"]},
          {ch:"ㅆ",id:"ss",name:"쌍시옷",ipa:"[s͈]",ph:"tense",syl:["쓰—","싸","쏘","쑤","씨"],words:["쌀","쓰레기","씨앗"]}]},
 {place:"치조음",where:"혀끝 · 윗잇몸",manner:"유음",tongue:"r",mark:"r",nasal:false,stop:false,mouth:{open:.45,tip:true},
  steps:["입을 벌리고 혀끝을 윗잇몸 바로 뒤로 들어 올려요.","혀끝으로 잇몸을 아주 짧게 ‘톡’ 치고 내려와요.","받침 ㄹ(‘알’)은 혀끝을 붙인 채 혀 옆으로 소리를 흘려요."],
  tip:"<b>거울 팁</b> 입을 크게 벌리면 혀끝이 올라갔다 내려오는 게 잘 보여요. ‘라라라’를 천천히 반복해요.",
  feel:["목에 손을 대면 떨려요. 울림소리예요.","바람은 거의 느껴지지 않아요."],
  errors:["혀끝을 오래 붙이면 ㄷ이나 ㄴ처럼 들려요.","혀끝을 안 올리면 소리가 사라져요."],
  sounds:[{ch:"ㄹ",id:"r",name:"리을",ipa:"[ɾ] / [l]",ph:"son",syl:["라","로","루","리","알"],words:["라면","오리","달","물"]}]},
 {place:"경구개음",where:"혀 앞 · 센입천장",manner:"파찰음",tongue:"pal",mark:"pal",nasal:false,stop:true,fric:true,mouth:{open:.25,round:true},
  steps:["혀끝은 아랫니 뒤에 두고, 혀 앞쪽 넓은 면을 입천장에 붙여요.","입술을 살짝 앞으로 내밀어요.","혀를 떼면서 막았던 바람을 ‘츠’처럼 비벼 내보내요."],
  tip:"<b>유도 팁</b> ㄷ 다음에 ㅅ을 빠르게 이어 붙인다고 생각해요. 막힘과 바람 비빔이 한 번에 나와요.",
  feel:["손등에 바람이 짧게 터진 뒤 살짝 비벼지듯 느껴져요.","ㅊ은 바람이 세고, ㅉ은 거의 없어요."],
  errors:["바람 비빔이 빠지면 ㄷ처럼 들려요(파열음화).","막힘이 빠지면 ㅅ처럼 들려요(마찰음화)."],
  sounds:[{ch:"ㅈ",id:"j",name:"지읒",ipa:"[tɕ]",ph:"lax",syl:["자","조","주","지"],words:["자동차","주스","지도"]},
          {ch:"ㅉ",id:"jj",name:"쌍지읒",ipa:"[tɕ͈]",ph:"tense",syl:["짜","쪼","쭈","찌"],words:["짜장","찌개","쪽"]},
          {ch:"ㅊ",id:"ch",name:"치읓",ipa:"[tɕʰ]",ph:"asp",syl:["차","초","추","치"],words:["치마","초","추워"]}]},
 {place:"연구개음",where:"혀 뒤 · 여린입천장",manner:"파열음",tongue:"vel",mark:"vel",nasal:false,stop:true,mouth:{open:.5},
  steps:["입을 벌리고 혀끝은 아랫니 뒤에 내려둬요.","혀 뒤쪽을 들어 입천장 안쪽에 붙여요.","혀 뒤를 ‘톡’ 떼면서 모음을 붙여요."],
  tip:"<b>유도 팁</b> 혀끝을 아랫니 뒤에 꼭 붙여 둔 채 ‘가’를 해 봐요. 혀 뒤가 저절로 올라가요. 하품하듯 ‘아—’ 하다가 ‘가’로 이어도 좋아요. 입안에 도구를 넣는 방법은 언어재활사와 함께할 때만 해요.",
  feel:["턱 아래 목 앞쪽에 손을 대면 혀 뒤가 올라가는 움직임이 느껴져요.","ㅋ은 손등에 바람이 세게 닿아요."],
  errors:["혀 앞으로 막으면 ㄷ처럼 들려요(전방화)."],
  sounds:[{ch:"ㄱ",id:"g",name:"기역",ipa:"[k]",ph:"lax",syl:["가","고","구","기"],words:["가방","고기","기차"]},
          {ch:"ㄲ",id:"kk",name:"쌍기역",ipa:"[k͈]",ph:"tense",syl:["까","꼬","꾸","끼"],words:["까치","꼬리","꿈"]},
          {ch:"ㅋ",id:"k",name:"키읔",ipa:"[kʰ]",ph:"asp",syl:["카","코","쿠","키"],words:["코","카메라","키"]}]},
 {place:"연구개음",where:"혀 뒤 · 여린입천장",manner:"비음",tongue:"vel",mark:"vel",nasal:true,stop:false,mouth:{open:.5},
  steps:["‘아’ 하고 입을 벌려요.","혀 뒤를 들어 입천장 안쪽에 붙이고 코로 소리를 보내요: 아—앙.","받침에서만 소리가 나요. 첫소리 ㅇ은 소리가 없어요."],
  tip:"<b>확인 팁</b> ‘앙’ 끝에서 코를 잡으면 소리가 막혀요.",
  feel:["콧방울에 손가락을 대면 떨림이 있어요.","목에 손을 대면 떨려요."],
  errors:["혀 앞으로 막으면 ‘안’처럼 들려요."],
  sounds:[{ch:"ㅇ",id:"ng",name:"이응(받침)",ipa:"[ŋ]",ph:"son",syl:["앙","옹","웅","잉"],words:["가방","공","사랑"]}]},
 {place:"성문음",where:"목 안",manner:"마찰음",tongue:"rest",mark:"glo",nasal:false,stop:false,fric:true,mouth:{open:.6},
  steps:["‘아’ 입모양으로 입을 편하게 벌려요.","목 깊은 곳에서 따뜻한 입김을 ‘하—’ 하고 내보내요.","입김이 나오는 동안 모음을 붙여요."],
  tip:"<b>유도 팁</b> 차가운 손을 녹이듯 ‘하—’ 입김을 불어 봐요. 거울에 김이 서리면 성공이에요.",
  feel:["손바닥에 따뜻하고 넓은 바람이 느껴져요.","거울을 입 앞에 대면 김이 서려요."],
  errors:["입김 없이 모음만 내면 소리가 사라져요.","목을 너무 조이면 거칠고 긁는 소리가 나요."],
  sounds:[{ch:"ㅎ",id:"h",name:"히읗",ipa:"[h]",ph:"asp",syl:["하—","하","호","후","히"],words:["하마","호랑이","휴지"]}]},
];
/* ---------- 모음 ---------- */
const VD=[
 {id:"a",ch:"ㅏ",name:"아",ipa:"[a]",vi:0,where:"입 크게 · 혀 낮게",mouth:{open:.6},tg:[[94,212],[106,208],[132,204],[176,198],[220,198],[248,214]],mk:[184,194],
  steps:["턱을 편하게 내려 입을 크게 벌려요.","혀는 입 바닥에 편하게 눕혀요.","목을 떨며 ‘아—’ 길게 소리 내요."],
  tip:"<b>거울 팁</b> 손가락 두 개가 세로로 들어갈 만큼 벌려요.",feel:["목에 손을 대면 떨려요.","턱 아래에 손을 대면 턱이 내려간 게 느껴져요."],
  errors:["입을 덜 벌리면 ‘어’처럼 들려요."],words:["아기","가방","바다"]},
 {id:"i",ch:"ㅣ",name:"이",ipa:"[i]",vi:20,where:"입 옆으로 · 혀 앞 높게",mouth:{open:.15,wide:1.15},tg:[[92,197],[104,168],[130,139],[168,134],[210,164],[240,196]],mk:[150,142],
  steps:["입꼬리를 옆으로 당겨 웃는 입을 만들어요.","혀 앞쪽을 입천장 가까이 높이 올려요.","목을 떨며 ‘이—’ 길게."],
  tip:"<b>거울 팁</b> 사진 찍을 때 ‘김치’ 하는 입모양이에요.",feel:["턱 아래에 손을 대면 혀가 올라가 단단해져요.","목에 손을 대면 떨려요."],
  errors:["혀가 덜 올라가면 ‘에’처럼 들려요.","입술이 둥글어지면 ‘위’처럼 들려요."],words:["이","기차","미소"]},
 {id:"u",ch:"ㅜ",name:"우",ipa:"[u]",vi:13,where:"입술 작게 내밀기 · 혀 뒤 높게",mouth:{open:.15,round:true},tg:[[93,204],[106,200],[130,190],[168,166],[208,140],[240,184]],mk:[212,138],
  steps:["입술을 작게 오므려 앞으로 쭉 내밀어요(뽀뽀 입).","혀 뒤쪽을 높이 올려요.","목을 떨며 ‘우—’ 길게."],
  tip:"<b>거울 팁</b> 빨대를 문 것처럼 입술 구멍을 작게 만들어요.",feel:["입꼬리에 손가락을 대면 입술이 앞으로 모여요.","목에 손을 대면 떨려요."],
  errors:["입술을 안 내밀면 ‘으’처럼 들려요.","입을 너무 벌리면 ‘오’처럼 들려요."],words:["우유","구두","두부"]},
 {id:"o",ch:"ㅗ",name:"오",ipa:"[o]",vi:8,where:"입술 둥글게 · 혀 뒤 중간",mouth:{open:.25,round:true},tg:[[93,206],[106,202],[130,194],[172,176],[212,158],[242,196]],mk:[214,156],
  steps:["입술을 동그랗게 모아 앞으로 내밀어요.","혀 뒤쪽을 조금 올려요.","목을 떨며 ‘오—’ 길게."],
  tip:"<b>거울 팁</b> 입술이 작은 동그라미가 돼요. ㅜ보다는 구멍이 조금 커요.",feel:["입꼬리에 손가락을 대면 입술이 앞으로 모여요.","목에 손을 대면 떨려요."],
  errors:["입술이 안 둥글면 ‘어’처럼 들려요.","너무 오므리면 ‘우’처럼 들려요."],words:["오리","고기","모자"]},
 {id:"eo",ch:"ㅓ",name:"어",ipa:"[ʌ]",vi:4,where:"입 중간 · 혀 뒤로",mouth:{open:.45},tg:[[93,208],[106,204],[132,196],[176,184],[216,176],[246,204]],mk:[206,174],
  steps:["‘아’보다 입을 조금 덜 벌려요.","입술은 둥글게 하지 말고 편하게 둬요.","혀를 살짝 뒤로 당기고 ‘어—’."],
  tip:"<b>구별 팁</b> ㅗ와 헷갈리면 거울로 입술을 봐요. ㅓ는 입술이 둥글지 않아요.",feel:["입꼬리에 손가락을 대면 입술이 앞으로 나오지 않아요.","목에 손을 대면 떨려요."],
  errors:["입술이 둥글어지면 ‘오’처럼 들려요.","입을 너무 벌리면 ‘아’처럼 들려요."],words:["어머니","버스","거북이"]},
 {id:"eu",ch:"ㅡ",name:"으",ipa:"[ɯ]",vi:18,where:"입 옆으로 · 혀 뒤 높게",mouth:{open:.12,wide:1.12},tg:[[92,202],[104,194],[128,182],[166,158],[206,145],[238,186]],mk:[200,146],
  steps:["이를 거의 다물고 입꼬리를 옆으로 당겨요.","입술은 내밀지 않아요.","혀 뒤를 올리고 ‘으—’."],
  tip:"<b>구별 팁</b> ㅜ와 혀 위치는 비슷하고 입술만 달라요. 거울로 입술을 확인해요.",feel:["입꼬리에 손가락을 대면 옆으로 당겨져 있어요.","목에 손을 대면 떨려요."],
  errors:["입술이 둥글어지면 ‘우’처럼 들려요.","입을 벌리면 ‘어’처럼 들려요."],words:["그네","스키","크다"]},
 {id:"e",ch:"ㅔ",name:"에",ipa:"[e]",vi:5,where:"입 조금 · 혀 앞 중간",mouth:{open:.3,wide:1.08},tg:[[92,201],[104,178],[130,156],[170,152],[212,174],[240,198]],mk:[152,158],
  steps:["‘이’에서 입을 조금 더 벌려요.","혀 앞쪽은 중간 높이로 내려요.","목을 떨며 ‘에—’ 길게."],
  tip:"<b>참고</b> 요즘 말에서는 ㅐ와 ㅔ가 거의 같게 소리 나요. 둘을 함께 연습해요.",feel:["목에 손을 대면 떨려요.","‘이’보다 턱이 조금 내려가요."],
  errors:["입을 덜 벌리면 ‘이’, 너무 벌리면 ‘아’처럼 들려요."],words:["게","세수","배"]},
];
const GLIDES=[{id:"ya",ch:"ㅑ",name:"야",ipa:"[ja]",vi:2,to:"a",words:["야구","양말","고양이"]},{id:"yeo",ch:"ㅕ",name:"여",ipa:"[jʌ]",vi:6,to:"eo",words:["여우","겨울","벼"]},
  {id:"yo",ch:"ㅛ",name:"요",ipa:"[jo]",vi:12,to:"o",words:["요요","교실","효도"]},{id:"yu",ch:"ㅠ",name:"유",ipa:"[ju]",vi:17,to:"u",words:["우유","휴지","유리"]}];
const vsyl=vi=>String.fromCharCode(0xAC00+(11*21+vi)*28);
VD.forEach(v=>{T['v_'+v.id]=v.tg;MARK['v_'+v.id]=v.mk;G.push({place:"단모음",where:v.where,manner:"모음",tongue:'v_'+v.id,mark:'v_'+v.id,nasal:false,stop:false,vowel:true,mouth:v.mouth,
  steps:v.steps,tip:v.tip,feel:v.feel,errors:v.errors,sounds:[{ch:v.ch,id:v.id,name:v.name,ipa:v.ipa,ph:"son",vi:v.vi,syl:[vsyl(v.vi)],words:v.words}]})});
GLIDES.forEach(v=>{const b=VD.find(x=>x.id===v.to),bn=b.name;G.push({place:"이중모음",where:`ㅣ에서 ${b.ch}로`,manner:"모음",tongue:'v_'+v.to,mark:'v_'+v.to,nasal:false,stop:false,vowel:true,glide:"i",mouth:b.mouth,
  steps:["‘이’ 입모양에서 시작해요. 입꼬리는 옆으로, 혀 앞은 높이.",`빠르게 ‘${bn}’ 입모양으로 미끄러져요.`,`두 모음을 하나처럼 짧게 이어요: 이${bn} → ${v.name}.`],
  tip:`<b>유도 팁</b> ‘이—${bn}’를 천천히 하다가 점점 빠르게 붙여 보세요.`,feel:["목에 손을 대면 처음부터 끝까지 떨려요.","거울로 보면 입모양이 ‘이’에서 바뀌는 게 보여요."],
  errors:[`‘이’로 시작하지 않으면 ‘${bn}’로 들려요.`,"‘이’를 너무 길게 끌면 두 글자로 들려요."],
  sounds:[{ch:v.ch,id:v.id,name:v.name,ipa:v.ipa,ph:"son",vi:v.vi,syl:[vsyl(v.vi)],words:v.words}]})});
const PLACES=[["단모음","혀 높이 · 앞뒤 · 입술"],["이중모음","ㅣ에서 미끄러지듯"],["양순음","두 입술"],["치조음","혀끝 · 윗잇몸"],["경구개음","혀 앞 · 센입천장"],["연구개음","혀 뒤 · 여린입천장"],["성문음","목 안"]];
const MANNERS=["모음","파열음","파찰음","마찰음","비음","유음"];
const ALL=[];G.forEach(g=>g.sounds.forEach(s=>ALL.push({g,s})));
const byId=id=>ALL.find(a=>a.s.id===id);
const GOAL=20;
/* ---------- drawings ---------- */
function smooth(p){let d=`M${p[0][0]} ${p[0][1]}`;for(let i=0;i<p.length-1;i++){const p0=p[i-1]||p[i],p1=p[i],p2=p[i+1],p3=p[i+2]||p2;
  d+=` C${(p1[0]+(p2[0]-p0[0])/6).toFixed(1)} ${(p1[1]+(p2[1]-p0[1])/6).toFixed(1)} ${(p2[0]-(p3[0]-p1[0])/6).toFixed(1)} ${(p2[1]-(p3[1]-p1[1])/6).toFixed(1)} ${p2[0]} ${p2[1]}`;}return d}
/* ---------- 움직이는 단면도 ---------- */
const VA=[[94,212],[106,208],[132,204],[176,198],[220,198],[248,214]]; // 모음 ‘아’ 혀 모양
const lerp=(a,b,t)=>a+(b-a)*t,ease=t=>t<.5?2*t*t:1-Math.pow(-2*t+2,2)/2;
const lerpPts=(A,B,t)=>A.map((p,i)=>[lerp(p[0],B[i][0],t),lerp(p[1],B[i][1],t)]);
function poseOf(g,k){
  if(k==='rest')return{tg:T.rest,o:.12,c:0,vel:0,r:0,w:1,p:0,tn:0};
  if(k==='vowel')return vowelPose('a');
  if(k==='start')return vowelPose('i');
  return{tg:T[g.tongue],o:g.mouth.closed?0:(g.mouth.open||0),c:g.mouth.closed?1:0,vel:g.nasal?1:0,r:g.mouth.round?(g.vowel?1:.5):0,w:g.mouth.wide||1,p:0,tn:0};
}
function mixPose(A,B,t){t=ease(Math.max(0,Math.min(1,t)));return{tg:lerpPts(A.tg,B.tg,t),o:lerp(A.o,B.o,t),c:lerp(A.c,B.c,t),vel:lerp(A.vel,B.vel,t),r:lerp(A.r,B.r,t),w:lerp(A.w,B.w,t),p:lerp(A.p||0,B.p||0,t),tn:lerp(A.tn||0,B.tn||0,t)}}
function vowelPose(v){const a=byId(v);return{tg:T['v_'+v],o:a.g.mouth.open||0,c:0,vel:0,r:a.g.mouth.round?1:0,w:a.g.mouth.wide||1,p:0,tn:0}}
function phasesOf(g,s,vn='아'){
  const ph=s.ph,airS=[.35,.6,.8,1.5][PHON[ph].air],P=(d,from,to,label,flow,voiced,str)=>({d,from,to,label,flow,voiced,str});
  if(g.vowel){
    if(g.glide)return[P(.6,'rest','start','‘이’ 입모양으로 시작','none',false,0),P(.35,'start','start','‘이’','mouth',true,.7),P(.45,'start','target','미끄러지듯 바꿔요','mouth',true,.7),P(1,'target','target',`‘${s.name}’ 이어서`,'mouth',true,.7),P(.6,'target','rest','쉬어요','none',false,0)];
    return[P(.7,'rest','target','입모양을 만들어요','none',false,0),P(1.6,'target','target',`목을 떨며 ‘${s.name}—’`,'mouth',true,.7),P(.6,'target','rest','쉬어요','none',false,0)];
  }
  if(s.id==='ng')return[P(.7,'rest','vowel','‘아’ 하고 입을 벌려요','mouth',true,.7),P(.5,'vowel','target','혀 뒤를 올려요','mouth',true,.7),P(1.2,'target','target','코로 ‘앙—’','nose',true,.8),P(.6,'target','rest','쉬어요','none',false,0)];
  const pre=P(.7,'rest','target',g.mouth.closed?'입술을 다물어요':g.tongue==='vel'?'혀 뒤를 올려요':g.tongue==='pal'?'혀 앞을 입천장에':g.tongue==='rest'?'입을 벌려요':'혀끝을 올려요','none',false,0);
  const vow=P(1,'vowel','vowel',`모음 ‘${vn}’, 목이 떨려요`,'mouth',true,.7),end=P(.6,'vowel','rest','쉬어요','none',false,0);
  let mid;
  if(g.nasal)mid=[P(1.2,'target','target','입은 막고 코로 소리','nose',true,.9),P(.3,'target','vowel','입을 열어요','mouth',true,.7)];
  else if(s.id==='r')mid=[P(.35,'target','target','혀끝으로 톡','mouth',true,.6),P(.3,'target','vowel','혀를 내려요','mouth',true,.7)];
  else if(g.mark==='glo')mid=[P(1.2,'target','target','목에서 입김 ‘하—’','fric',false,1.4),P(.25,'target','vowel','모음으로 이어요','mouth',true,.7)];
  else if(g.fric&&!g.stop)mid=[P(1.4,'target','target','좁은 틈으로 바람 ‘스—’','fric',false,ph==='tense'?1.1:1.4),P(.3,'target','vowel','바람 끝에 모음','fric',false,1)];
  else{
    mid=[P(.9,'target','target',ph==='tense'?'꽉 막고 힘을 줘요':'바람을 막아 모아요','build',false,ph==='tense'?.4:1)];
    if(g.fric)mid.push(P(ph==='asp'?.5:.35,'target','vowel','떼면서 비벼 내보내요','fric',false,airS+.4));
    else mid.push(P(ph==='asp'?.5:ph==='tense'?.15:.25,'target','vowel',ph==='asp'?'‘훅’ 세게 터뜨려요':'‘톡’ 터뜨려요','burst',false,airS));
  }
  return[pre,...mid,vow,end];
}
const PATH_M="M278 340 C276 270 270 200 250 160 C236 134 200 134 160 138 C130 141 108 143 100 148 C92 156 88 170 80 175 L22 176";
const PATH_N="M278 340 C276 270 278 200 270 150 C262 104 200 86 120 94 C92 98 70 104 52 112 L24 129";
function sagittalAnim(g){
  const [mx,my]=MARK[g.mark];
  const vert=[0,1,2,3,4,5,6].map(i=>`<rect x="304" y="${100+i*38}" width="30" height="31" rx="9" fill="var(--bone2)" opacity=".9"/>`).join('');
  return `<svg viewBox="0 40 340 310" id="sagA" role="img" aria-label="입안 옆모습 애니메이션">
  <defs>
    <linearGradient id="gSkin" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="var(--skin)"/><stop offset="1" stop-color="var(--skin-2)"/></linearGradient>
    <linearGradient id="gTon" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--tongue)"/><stop offset="1" stop-color="var(--tongue-2)"/></linearGradient>
    <linearGradient id="gCav" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="var(--cav)"/><stop offset="1" stop-color="var(--cav-2)"/></linearGradient>
    <linearGradient id="gLip" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="var(--lip)"/><stop offset="1" stop-color="var(--flesh)"/></linearGradient>
    <linearGradient id="gTooth" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#E6DFD0"/></linearGradient>
    <linearGradient id="gFade" gradientUnits="userSpaceOnUse" x1="0" y1="40" x2="0" y2="76"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
    <mask id="mFade"><rect x="0" y="40" width="340" height="320" fill="url(#gFade)"/></mask>
  </defs>
  <g mask="url(#mFade)">
  <path d="M84 40 C68 44 58 52 55 62 L26 108 Q13 122 24 131 Q33 136 47 134 Q45 142 40 150 L70 150 L60 200 L100 236 L150 258 L204 268 L206 300 L196 350 L340 350 L340 40 Z" fill="url(#gSkin)"/>
  ${vert}
  <path d="M60 200 L110 224 Q180 250 258 305 L260 330 Q180 272 110 244 L56 216 Z" fill="var(--flesh)"/>
  <path d="M196 350 L200 288 L258 298 L262 350 Z" fill="url(#gSkin)"/>
  <g id="aJaw"><path d="M44 196 Q27 216 37 238 Q48 262 78 270 Q140 282 204 270 L208 302 L196 302 L240 302 L258 305 Q180 250 110 224 L60 198 Z" fill="url(#gSkin)"/>
    <path d="M88 204 Q92 238 124 248 Q172 254 212 238" fill="none" stroke="var(--bone2)" stroke-width="8" stroke-linecap="round" opacity=".55"/></g>
  <path d="M68 116 C56 108 58 92 78 88 C140 64 232 70 272 96 L288 132 L288 345 L262 345 L258 305 Q180 250 110 224 L88 214 L60 200 L40 176 L44 150 Z" fill="url(#gCav)"/>
  <path d="M74 100 L50 108 Q32 118 26 129 L40 133 L68 122 Z" fill="var(--cav)"/>
  <path d="M92 92 Q120 80 168 86 Q186 90 176 95 Q140 94 98 99 Q86 98 92 92 Z" fill="var(--flesh)" opacity=".55"/>
  <path d="M98 104 Q140 94 200 100 Q214 104 202 108 Q150 106 104 110 Q92 109 98 104 Z" fill="var(--flesh)" opacity=".5"/>
  <path d="M72 118 Q140 104 214 110 L214 103 Q140 97 72 111 Z" fill="var(--bone2)"/>
  <path d="M47 134 Q45 142 40 150 L80 150 L86 147 L72 127 L58 126 Z" fill="url(#gSkin)"/>
  <path d="M70 127 L86 146 L90 151 L78 151 L68 136 Z" fill="var(--flesh)"/>
  <path d="M70 128 L86 146 Q96 136 108 140 Q150 114 215 122 L216 110 Q150 106 100 116 L70 120 Z" fill="var(--flesh)"/>
  <path d="M290 100 Q298 210 292 345" fill="none" stroke="var(--flesh)" stroke-width="10" stroke-linecap="round"/>
  <path d="M262 264 Q250 276 262 296" fill="none" stroke="var(--flesh)" stroke-width="5" stroke-linecap="round"/>
  <path d="M260 300 Q246 314 256 336" fill="none" stroke="var(--bone2)" stroke-width="5" stroke-linecap="round" opacity=".85"/>
  <path d="M266 336 h18 M266 344 h18" stroke="var(--bone2)" stroke-width="3" stroke-linecap="round" opacity=".7"/>
  <path id="pM" d="${PATH_M}" fill="none" stroke="var(--lab-l)" stroke-opacity=".18" stroke-width="2" stroke-dasharray="2 6"/>
  <path id="pN" d="${PATH_N}" fill="none" stroke="var(--voice)" stroke-opacity="${g.nasal?.3:0}" stroke-width="2" stroke-dasharray="2 6"/>
  <path id="aVel" fill="none" stroke="var(--flesh)" stroke-width="12" stroke-linecap="round"/>
  <circle id="aUv" r="6.5" fill="var(--flesh)"/>
  <path id="aTon" fill="url(#gTon)"/>
  <path id="aTonHi" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="2.5" stroke-linecap="round"/>
  <path d="M75 143 Q83 137 91 143 L90 160 Q88 172 82 175 Q78 172 77 160 Z" fill="url(#gTooth)" stroke="#CFC6B4" stroke-width=".8"/>
  <g id="aJaw2"><path d="M86 196 Q98 200 110 208 L104 218 Q92 214 84 208 Z" fill="var(--flesh)"/>
    <path d="M82 200 Q87 206 93 201 L92 187 Q90 176 86 174 Q82 178 82 187 Z" fill="url(#gTooth)" stroke="#CFC6B4" stroke-width=".8"/></g>
  <path id="aUL" fill="url(#gLip)"/>
  <path id="aLL" fill="url(#gLip)"/>
  <g id="aGl" stroke="var(--lab-l)" stroke-width="2.2" fill="none" stroke-linecap="round"><path d="M276 322 l10 -5"/><path d="M276 312 l10 5"/></g>
  <g id="aVib" opacity="0" stroke="var(--voice)" fill="none" stroke-width="1.8" stroke-linecap="round"><path d="M268 311 q-5 7 0 14"/><path d="M261 306 q-8 12 0 24"/><path d="M254 301 q-11 17 0 34"/></g>
  <g id="aPts"></g>
  <circle id="aMark" cx="${mx}" cy="${my}" r="9" fill="none" stroke="var(--voice)" stroke-width="2.5"/>
  <circle id="aBurst" cx="${mx}" cy="${my}" r="6" fill="none" stroke="var(--air)" stroke-width="3" opacity="0"/>
  </g>
  <g font-size="9.5" font-weight="600">
   <text x="190" y="84" text-anchor="middle" fill="var(--lab-l)" opacity=".8">코안</text>
   <text x="150" y="121" text-anchor="middle" fill="var(--lab-d)">센입천장</text>
   <text x="252" y="${g.nasal?116:110}" text-anchor="middle" fill="var(--lab-l)" opacity=".8">여린입천장</text>
   <text x="186" y="230" text-anchor="middle" fill="#fff" opacity=".75">혀</text>
   <text x="2" y="206" fill="var(--muted)">입술</text>
   <text x="236" y="334" fill="var(--lab-l)" opacity=".8">성문</text></g></svg>`;
}
let anim=null;
function stopAnim(){if(typeof miscRaf!=='undefined'){miscRaf.forEach(cancelAnimationFrame);miscRaf.length=0}if(anim){cancelAnimationFrame(anim.raf);anim=null}if(typeof qAnim!=='undefined'&&qAnim){cancelAnimationFrame(qAnim.raf);qAnim=null}}
function startAnim(g,s,custom){
  stopAnim();const svg=ROOT.querySelector('#sagA');if(!svg)return;
  const el=id=>svg.querySelector('#'+id);
  const smp=p=>{const L=p.getTotalLength(),a=[];for(let i=0;i<=200;i++){const q=p.getPointAtLength(L*i/200);a.push([q.x,q.y])}return a};
  const SM=smp(el('pM')),SN=smp(el('pN'));
  const scIdx=m=>{let bi=0,bd=1e9;SM.forEach((p,i)=>{const d=(p[0]-m[0])**2+(p[1]-m[1])**2;if(d<bd){bd=d;bi=i}});return bi/200},sc=scIdx(MARK[g.mark]);
  const phases=custom?custom.phases:phasesOf(g,s),total=phases.reduce((a,p)=>a+p.d,0),starts=[];phases.reduce((a,p)=>{starts.push(a);return a+p.d},0);
  const poses=custom?custom.poses:{rest:poseOf(g,'rest'),target:poseOf(g,'target'),vowel:poseOf(g,'vowel'),start:poseOf(g,'start')};
  phases.forEach(p=>{p.sc=p.mark?scIdx(p.mark):sc});
  const NS='http://www.w3.org/2000/svg',ptsG=el('aPts'),P=[];
  for(let i=0;i<50;i++){const c=document.createElementNS(NS,'circle');c.setAttribute('r','2.6');c.setAttribute('opacity','0');ptsG.appendChild(c);P.push({c,alive:false})}
  const frontA=ROOT.querySelector('#frontA'),phNow=ROOT.querySelector('#phNow');let lastI=-1;
  const chips=[...ROOT.querySelectorAll('.ph')],playB=ROOT.querySelector('#aPlay'),slowB=ROOT.querySelector('#aSlow');
  const A={raf:0,t:0,last:performance.now(),speed:1,playing:true,acc:0};anim=A;
  const at=t=>{let x=t%total;for(let i=0;i<phases.length;i++){if(x<phases[i].d)return{i,u:x/phases[i].d,p:phases[i]};x-=phases[i].d}const i=phases.length-1;return{i,u:1,p:phases[i]}};
  function drawPose(q){
    const tip=q.tg[0];
    // 혀 아랫면: 혀끝은 얇게(윗면 바로 아래), 앞쪽은 점점 두껍게, 그다음 입바닥으로 — 혀끝만 들려도 몸통이 통째로 들리지 않게
    const tg=q.tg,fx=Math.min(146,tip[0]+34),fl=[fx,224+(fx-110)*.42],d1=[tip[0]+5,tip[1]+7];
    const under=smooth([[153,242],fl,d1,tip]);
    el('aTon').setAttribute('d',smooth([...tg,[262,262]])+` L258 305 Q203.4 266.5 153 242 `+under.slice(under.indexOf('C'))+' Z');
    el('aTonHi').setAttribute('d',smooth(q.tg.map(([x,y],i)=>[x+(i?0:4),y+5])));
    const yU=166+11*q.c,yL=lerp(184+q.o*24,177,q.c),dj=(q.o*24).toFixed(1),f=n=>n.toFixed(1);
    el('aJaw').setAttribute('transform',`translate(0 ${dj})`);el('aJaw2').setAttribute('transform',`translate(0 ${dj})`);
    el('aUL').setAttribute('d',`M40 149 Q29 ${f((149+yU)/2)} 37 ${f(yU)} Q50 ${f(yU+3)} 62 ${f(yU+1)} Q72 ${f(yU-1)} 77 ${f(yU-5)} L77 150 Q60 146 40 149 Z`);
    el('aLL').setAttribute('d',`M37 ${f(yL)} Q50 ${f(yL-3)} 62 ${f(yL-1)} Q72 ${f(yL+1)} 78 ${f(yL+5)} L80 ${f(yL+14)} Q62 ${f(yL+24)} 46 ${f(yL+22)} Q29 ${f(yL+12)} 37 ${f(yL)} Z`);
    const tr=`translate(${(-7*q.r).toFixed(1)} 0)`;el('aUL').setAttribute('transform',tr);el('aLL').setAttribute('transform',tr);
    const v=q.vel,ex=lerp(280,246,v),ey=lerp(140,178,v);
    el('aVel').setAttribute('d',`M215 123 Q${f(lerp(248,238,v))} ${f(lerp(124,140,v))} ${f(ex)} ${f(ey)}`);
    el('aUv').setAttribute('cx',f(ex));el('aUv').setAttribute('cy',f(ey));
  }
  function frame(now){
    const dt=Math.min(.05,(now-A.last)/1000)*A.speed;A.last=now;if(A.playing)A.t+=dt;
    if(custom&&custom.once&&A.t>=total){A.t=total-.0005;if(!A.ended){A.ended=true;setPlay(false)}}
    const {i,u,p}=at(A.t),sc=p.sc;
    const q=mixPose(poses[p.from],poses[p.to],p.from===p.to?0:u);
    if(p.flow==='build'){q.p=(g.mouth.closed?.9:.35)*Math.min(1,u*1.6)*(p.str<.6?1:.7);q.tn=p.str<.6?.8:.2}else if(p.flow==='burst'){q.p=Math.max(0,.6*(1-u*3));q.tn=0}
    drawPose(q);
    if(frontA)frontA.innerHTML=frontSVG(q,120,0,'foA');
    if(i!==lastI){lastI=i;const ci=p.chip!=null?p.chip:(custom?-1:i);chips.forEach((c,k)=>c.classList.toggle('on',k===ci));if(phNow)phNow.textContent=p.label;if(custom&&custom.onPhase)custom.onPhase(p,i)}
    el('aVib').setAttribute('opacity',p.voiced?(.45+.45*Math.sin(A.t*30)).toFixed(2):'0');
    el('aGl').setAttribute('transform',p.voiced?`translate(${(Math.sin(A.t*95)*1.6).toFixed(2)} 0)`:'');
    if(custom){const mk=el('aMark'),bu=el('aBurst');if(p.mark){mk.setAttribute('cx',p.mark[0]);mk.setAttribute('cy',p.mark[1]);bu.setAttribute('cx',p.mark[0]);bu.setAttribute('cy',p.mark[1]);mk.setAttribute('opacity','1')}else mk.setAttribute('opacity','0')}
    else el('aMark').setAttribute('opacity',p.from==='target'&&p.to==='target'?'1':'.25');
    const br=el('aBurst');if(p.flow==='burst'){br.setAttribute('r',(6+u*24).toFixed(1));br.setAttribute('opacity',(1-u).toFixed(2))}else br.setAttribute('opacity','0');
    if(A.playing){
      if(p.flow!=='none'){A.acc+=dt*p.str*45;while(A.acc>=1){A.acc-=1;const q=P.find(x=>!x.alive);if(q)Object.assign(q,{alive:true,s:0,nose:p.flow==='nose',v:.28+Math.random()*.12,j:Math.random()*2-1,voiced:p.voiced})}}
      P.forEach(q=>{if(!q.alive)return;let v=q.v;
        if(!q.nose){
          if(p.flow==='build'&&q.s>sc-.03&&q.s<sc+.02){q.s=sc-.03-Math.random()*.035;v=0}
          else if(p.flow==='burst'&&q.s<sc+.12)v*=5;
          else if(p.flow==='fric'&&q.s>sc-.05)v*=2.8;
        }
        q.s+=v*dt;if(q.s>=1)q.alive=false});
    }
    P.forEach(q=>{if(!q.alive){q.c.setAttribute('opacity','0');return}const S=q.nose?SN:SM,pt=S[Math.min(200,Math.floor(q.s*200))];
      q.c.setAttribute('cx',(pt[0]+q.j*2.2).toFixed(1));q.c.setAttribute('cy',(pt[1]+q.j*2.2).toFixed(1));
      q.c.setAttribute('fill',q.voiced?'var(--voice)':'var(--air)');q.c.setAttribute('opacity',(q.s>.85?(1-q.s)/.15:1).toFixed(2))});
    A.raf=requestAnimationFrame(frame);
  }
  const setPlay=on=>{A.playing=on;if(playB)playB.textContent=on?'일시정지':'재생'};
  if(matchMedia('(prefers-reduced-motion: reduce)').matches){A.t=starts[1]+.01;setPlay(false)}
  if(playB)playB.onclick=()=>setPlay(!A.playing);
  if(slowB)slowB.onclick=()=>{A.speed=A.speed===1?.4:1;slowB.setAttribute('aria-pressed',A.speed<1)};
  chips.forEach((c,k)=>c.onclick=()=>{const j=custom?phases.findIndex(p=>p.chip===k):k;if(j>=0){A.t=starts[j]+.001;A.ended=false;if(custom&&custom.once)setPlay(true)}});
  A.restart=()=>{A.t=0;A.ended=false;setPlay(true)};
  ROOT.querySelectorAll('.vsel button').forEach(b=>b.onclick=()=>{const v=b.dataset.v;poses.vowel=vowelPose(v);
    ROOT.querySelectorAll('.vsel button').forEach(x=>x.setAttribute('aria-pressed',x===b));
    phasesOf(g,s,byId(v).s.name).forEach((np,k)=>{phases[k].label=np.label;if(chips[k])chips[k].textContent=`${k+1}. ${np.label}`});lastI=-1;A.t=0});
  A.raf=requestAnimationFrame(frame);
  return A;
}
let clipN=0;
function frontSVG(q,size=150,air=0,id='fo'+(clipN++)){
  /* q: o 벌림 c 다묾 r 오므림 w 옆으로 p 볼 부풀기 tn 힘 tg 혀 */
  const f=n=>n.toFixed(1),cx=80,o=Math.max(0,q.o||0),c=q.c||0,r=q.r||0,w=q.w||1,puff=q.p||0,tn=q.tn||0,wide=Math.max(0,(w-1)/.15);
  const jaw=o*(1-c)*14,cy=66+jaw*.35;
  const hw=34*(1+.22*wide)*(1-.5*r), oh=Math.max(0,(o*46+2)*(1-c)-r*2);
  const lift=4*wide-3*r, ut=6.5+6*r-2*tn, lt=9+7*r-2.5*tn;
  const top=cy-oh*.47, bot=cy+oh*.53, L=cx-hw, R=cx+hw, yc=cy-lift;
  const bowX=hw*.22, bowDip=ut*.42+1.2*r;   // 큐피드 활
  // 입 틈(안쪽) 경계: 윗입술 아래선 / 아랫입술 윗선
  const innerTop=`M${f(L)} ${f(yc)} C${f(cx-hw*.55)} ${f(top-oh*.08)} ${f(cx-bowX)} ${f(top)} ${cx} ${f(top+.5)} C${f(cx+bowX)} ${f(top)} ${f(cx+hw*.55)} ${f(top-oh*.08)} ${f(R)} ${f(yc)}`;
  const innerBot=`C${f(cx+hw*.6)} ${f(bot+oh*.18)} ${f(cx-hw*.6)} ${f(bot+oh*.18)} ${f(L)} ${f(yc)}`;
  const openPath=innerTop+' '+innerBot+' Z';
  // 윗입술 바깥선(큐피드 활) → 안쪽선
  const upper=`M${f(L-2.5)} ${f(yc+.5)} C${f(cx-hw*.8)} ${f(top-ut*.55)} ${f(cx-bowX*1.9)} ${f(top-ut*1.35)} ${f(cx-bowX)} ${f(top-ut)} Q${cx} ${f(top-ut+bowDip)} ${f(cx+bowX)} ${f(top-ut)} C${f(cx+bowX*1.9)} ${f(top-ut*1.35)} ${f(cx+hw*.8)} ${f(top-ut*.55)} ${f(R+2.5)} ${f(yc+.5)} L${f(R)} ${f(yc)} C${f(cx+hw*.55)} ${f(top-oh*.08)} ${f(cx+bowX)} ${f(top)} ${cx} ${f(top+.5)} C${f(cx-bowX)} ${f(top)} ${f(cx-hw*.55)} ${f(top-oh*.08)} ${f(L)} ${f(yc)} Z`;
  const lower=`M${f(L-2.5)} ${f(yc+.5)} L${f(L)} ${f(yc)} C${f(cx-hw*.6)} ${f(bot+oh*.18)} ${f(cx+hw*.6)} ${f(bot+oh*.18)} ${f(R)} ${f(yc)} L${f(R+2.5)} ${f(yc+.5)} C${f(cx+hw*.85)} ${f(bot+lt*1.45)} ${f(cx-hw*.85)} ${f(bot+lt*1.45)} ${f(L-2.5)} ${f(yc+.5)} Z`;
  const chinY=118+jaw;
  const face=`M22 10 Q22 0 36 0 L124 0 Q138 0 138 10 L138 62 Q${f(140+4*puff)} ${f(92+jaw*.5)} ${f(118+6*puff)} ${f(104+jaw*.8)} Q100 ${f(chinY+8)} 80 ${f(chinY+8)} Q60 ${f(chinY+8)} ${f(42-6*puff)} ${f(104+jaw*.8)} Q${f(20-4*puff)} ${f(92+jaw*.5)} 22 62 Z`;
  const chk=sx=>`${puff>.3?`<ellipse cx="${f(cx+sx*(40+4*puff))}" cy="${f(cy-2)}" rx="${f(10+8*puff)}" ry="${f(9+8*puff)}" fill="#F9DECB" opacity="${f(.55*puff)}"/>`:''}<ellipse cx="${f(cx+sx*(37+4*puff-6*r))}" cy="${f(cy-5-7*wide+2*puff)}" rx="${f(13+6*puff+3*wide)}" ry="${f(10+7*puff+2*wide)}" fill="url(#${id}ck)" opacity="${f(.5+.5*puff+.3*wide)}"/>`;
  const hollow=r>.3?[-1,1].map(sx=>`<path d="M${f(cx+sx*24)} ${f(cy-14)} q${sx*-7} 15 0 30" fill="none" stroke="var(--skin-2)" stroke-width="3" opacity="${f(.45*r)}" stroke-linecap="round"/>`).join(''):'';
  const folds=[-1,1].map(sx=>`<path d="M${f(cx+sx*10)} 43 Q${f(cx+sx*(21+8*wide))} ${f(cy-6)} ${f(cx+sx*(hw+4))} ${f(yc+3)}" fill="none" stroke="var(--skin-2)" stroke-width="1.8" opacity="${f(.22+.5*wide+.2*o)}" stroke-linecap="round"/>`).join('');
  let inner='';
  if(oh>2){
    const th=Math.min(9,oh*.42),tw=hw*.74,tipUp=q.tg&&q.tg[0][1]<166,n=6,teeth=[];
    for(let k=0;k<n;k++){const x0=cx-tw+k*(2*tw/n),x1=x0+2*tw/n;const curve=Math.abs((k+.5)/n-.5)*2;const h=th*(1-.18*curve);
      teeth.push(`<path d="M${f(x0+.4)} ${f(top-1)} L${f(x1-.4)} ${f(top-1)} L${f(x1-.8)} ${f(top-1+h)} Q${f((x0+x1)/2)} ${f(top+h+.8)} ${f(x0+.8)} ${f(top-1+h)} Z" fill="url(#${id}th)" stroke="#D9D0BE" stroke-width=".5"/>`)}
    const lowerTeeth=(o>.22||o<.14)?`<rect x="${f(cx-tw*.85)}" y="${f(bot-Math.min(6,oh*.3))}" width="${f(tw*1.7)}" height="9" rx="2" fill="#EFE9DD"/>`:'';
    inner=`<clipPath id="${id}c"><path d="${openPath}"/></clipPath><path d="${openPath}" fill="url(#${id}cv)"/><g clip-path="url(#${id}c)">
      ${oh>8?`<ellipse cx="${cx}" cy="${f(bot+2)}" rx="${f(hw*.62)}" ry="${f(oh*.42)}" fill="url(#${id}tg)"/><path d="M${cx} ${f(bot-oh*.3)} L${cx} ${f(bot+2)}" stroke="var(--tongue-2)" stroke-width="1" opacity=".5"/><ellipse cx="${f(cx-hw*.15)}" cy="${f(bot-oh*.18)}" rx="${f(hw*.16)}" ry="2.2" fill="#fff" opacity=".28"/>`:''}
      ${tipUp?`<ellipse cx="${cx}" cy="${f(top+th+3)}" rx="${f(hw*.27)}" ry="4.5" fill="url(#${id}tg)"/>`:''}
      <path d="M${f(cx-tw-2)} ${f(top-3)} L${f(cx+tw+2)} ${f(top-3)} L${f(cx+tw+2)} ${f(top+1)} L${f(cx-tw-2)} ${f(top+1)} Z" fill="#E7A9A6" opacity=".9"/>
      ${teeth.join('')}${lowerTeeth}</g>`;
  }else inner=`<path d="M${f(L+1)} ${f(yc)} Q${f(cx-hw*.45)} ${f(yc+1.5+2*tn)} ${cx} ${f(yc+.6)} Q${f(cx+hw*.45)} ${f(yc+1.5+2*tn)} ${f(R-1)} ${f(yc)}" stroke="#7A3A3A" stroke-width="${f(1.4+tn)}" fill="none" opacity=".85" stroke-linecap="round"/>`;
  // 오므림: 앞으로 나온 입술 — 바깥 그림자 고리 + 입술 주름
  const pout=r>.15?`<ellipse cx="${cx}" cy="${f(cy)}" rx="${f(hw+7+4*r)}" ry="${f((oh/2+ut+lt)/2+6+3*r)}" fill="var(--skin-2)" opacity="${f(.32*r)}"/>
    ${r>.5?[-1,1].flatMap(sx=>[.45,.8].map(k=>`<path d="M${f(cx+sx*hw*k)} ${f(top-ut*.5)} Q${f(cx+sx*hw*(k+.04))} ${f(cy)} ${f(cx+sx*hw*k)} ${f(bot+lt*.5)}" fill="none" stroke="#9E4F50" stroke-width=".6" opacity="${f(.25*r)}"/>`)).join(''):''}`:'';
  const under=`<ellipse cx="${cx}" cy="${f(bot+lt*1.6+2)}" rx="${f(hw*.7)}" ry="3.5" fill="var(--skin-2)" opacity=".35"/>`;
  const gloss=`<ellipse cx="${f(cx-hw*.05)}" cy="${f(bot+lt*.62)}" rx="${f(hw*.42)}" ry="${f(lt*.28)}" fill="#fff" opacity="${f(.2+.15*r)}"/><path d="M${f(cx-bowX*1.6)} ${f(top-ut-1.2)} Q${cx} ${f(top-ut+bowDip-1.4)} ${f(cx+bowX*1.6)} ${f(top-ut-1.2)}" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width=".9"/>`;
  let puffs='';for(let i=0;i<air;i++)puffs+=`<path class="flow" d="M${cx-14+i*14} ${f(bot+lt+12)} q-4 10 0 20" style="stroke-width:2"/>`;
  return `<svg viewBox="0 0 160 134" width="${size}" style="max-width:100%;display:block" role="img" aria-label="정면 입모양">
   <defs><linearGradient id="${id}sk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--skin)"/><stop offset="1" stop-color="var(--skin-2)" stop-opacity=".75"/></linearGradient>
    <radialGradient id="${id}ck"><stop offset="0" stop-color="var(--skin-2)" stop-opacity=".55"/><stop offset="1" stop-color="var(--skin-2)" stop-opacity="0"/></radialGradient>
    <linearGradient id="${id}lu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--lip)"/><stop offset="1" stop-color="#A94E52"/></linearGradient>
    <linearGradient id="${id}ll" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#C96A68"/><stop offset=".55" stop-color="var(--lip)"/><stop offset="1" stop-color="#A94E52"/></linearGradient>
    <radialGradient id="${id}cv" cx=".5" cy=".3" r=".8"><stop offset="0" stop-color="#6B2A32"/><stop offset="1" stop-color="var(--cav)"/></radialGradient>
    <linearGradient id="${id}tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--tongue)"/><stop offset="1" stop-color="var(--tongue-2)"/></linearGradient>
    <linearGradient id="${id}th" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#EDE5D4"/></linearGradient></defs>
   <path d="${face}" fill="url(#${id}sk)"/>
   ${chk(-1)}${chk(1)}${hollow}
   <path d="M73 20 Q80 34 87 20" fill="none" stroke="var(--skin-2)" stroke-width="1.6" opacity=".45"/><ellipse cx="80" cy="35" rx="9.5" ry="5" fill="var(--skin-2)" opacity=".75"/><ellipse cx="70.5" cy="36.5" rx="4.2" ry="2.6" fill="#B9826B"/><ellipse cx="89.5" cy="36.5" rx="4.2" ry="2.6" fill="#B9826B"/>
   <path d="M${cx-4} 42 Q${cx-4.5} ${f((42+top-ut)/2)} ${cx-bowX} ${f(top-ut-1)} M${cx+4} 42 Q${cx+4.5} ${f((42+top-ut)/2)} ${cx+bowX} ${f(top-ut-1)}" stroke="var(--skin-2)" stroke-width="1.3" fill="none" opacity=".5"/>
   ${folds}${pout}${under}
   ${inner}<path d="${upper}" fill="url(#${id}lu)"/><path d="${lower}" fill="url(#${id}ll)"/>${gloss}
   <path d="M${f(cx-18)} ${f(chinY-4)} Q${cx} ${f(chinY+2)} ${f(cx+18)} ${f(chinY-4)}" fill="none" stroke="var(--skin-2)" stroke-width="1.6" opacity=".4" stroke-linecap="round"/>${puffs}</svg>`;
}
function frontView(g,ph,size=160){return frontSVG(poseOf(g,'target'),size,PHON[ph].air)}

const CHO={g:0,kk:1,n:2,d:3,tt:4,r:5,m:6,b:7,pp:8,s:9,ss:10,j:12,jj:13,ch:14,k:15,t:16,p:17,h:18};
const hg=(c,v,j=0)=>String.fromCharCode(0xAC00+(c*21+v)*28+j);

/* ---------- 말랑말랑 연결부 ---------- */
// 말랑말랑 색(보라·코랄·민트)에 맞춘 변수. 살·혀·입안 색은 원본 그대로.
const VARS={'--accent':'#5B4BFF','--on-accent':'#fff','--accent-soft':'#ECEAFF','--sunk':'#F0EEF8','--ink':'#1B1A33','--muted':'#5D5B76','--line':'#E6E3F2',
 '--air':'#FF6B3D','--voice':'#14A06E','--tongue':'#E8899A','--tongue-2':'#C35E72','--skin':'#F2C8AF','--skin-2':'#DDA286','--lip':'#CF7570','--cav':'#4A1F25','--cav-2':'#6B2F37',
 '--flesh':'#E0978B','--bone2':'#F1E8D6','--lab-d':'#5A332C','--lab-l':'#FBE6E1','--tissue':'#F3CFC6','--bone':'#FFFFFF','--cavity':'#F0EEF8'};
const CSS=`.art{color:var(--ink)}.art .diagram{padding:6px 6px 0}.art .diagram svg{display:block;width:100%;height:auto;border-radius:18px}
.art .frontrow{display:grid;grid-template-columns:104px 1fr;gap:12px;align-items:center;padding:6px 10px 4px}
.art .label{font-size:12px;color:var(--muted);font-weight:700}.art .phnow{font-size:17px;font-weight:800;min-height:1.5em}
.art .note{font-size:12px;color:var(--muted);margin-top:2px}
.art .vsel{display:flex;gap:6px;flex-wrap:wrap;padding:8px 10px 2px;align-items:center}.art .vsel span{font-size:12px;color:var(--muted);font-weight:700;margin-right:4px}
.art .vsel button{border:0;background:var(--sunk);border-radius:12px;min-width:44px;height:44px;font-weight:800;font-size:17px;cursor:pointer;color:var(--ink)}
.art .vsel button[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.art .phs{display:flex;flex-wrap:wrap;gap:6px;padding:6px 10px 0}
.art .ph{font-size:12.5px;font-weight:700;padding:7px 11px;border-radius:99px;background:var(--sunk);color:var(--muted);cursor:pointer;border:0;transition:background .25s,color .25s}
.art .ph.on{background:var(--accent);color:var(--on-accent)}
.art .ctl{display:flex;gap:8px;padding:10px;align-items:center;flex-wrap:wrap}
.art .ctl button{border:0;background:var(--sunk);border-radius:12px;padding:10px 14px;min-height:44px;font-size:13px;font-weight:700;cursor:pointer;color:var(--ink)}
.art .ctl button[aria-pressed="true"]{background:var(--accent-soft);color:var(--accent)}
.art .lgd{font-size:12px;color:var(--muted);display:flex;gap:10px;margin-left:auto;flex-wrap:wrap;font-weight:600}
.art .lgd i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px}
.art .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.art button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.art .foot{font-size:12px;color:var(--muted);line-height:1.5;padding:0 10px 10px}`;

/** 이 글자(ㅅ, ㄲ, ㅓ …)의 애니메이션이 있는가 */
export function hasSound(ch){return ALL.some(a=>a.s.ch===ch)}
export function soundInfo(ch){const a=ALL.find(x=>x.s.ch===ch);return a?{id:a.s.id,name:a.s.name,ipa:a.s.ipa,place:a.g.place,manner:a.g.manner,phonation:PHON[a.s.ph].t,note:PHON[a.s.ph].note}:null}

/** container 안에 단면도 + 정면 입모양 + 단계 칩 + 재생 조절을 그리고 움직인다. 반환: 정리 함수 */
export function mount(container,ch,opts={}){
  const a=ALL.find(x=>x.s.ch===ch);if(!a)return()=>{};
  const {g,s}=a;ROOT=container;clipN=0;
  if(!document.getElementById('art-css')){const st=document.createElement('style');st.id='art-css';st.textContent=CSS;document.head.appendChild(st)}
  container.classList.add('art');Object.entries(VARS).forEach(([k,v])=>container.style.setProperty(k,v));
  const reduce=typeof matchMedia!=='undefined'&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  container.innerHTML=`<div class="diagram">${sagittalAnim(g)}</div>
   <div class="frontrow"><div id="frontA"></div><div style="min-width:0"><div class="label">지금</div><div class="phnow" id="phNow" aria-hidden="true"></div><div class="note">왼쪽은 거울로 볼 때의 입모양이에요.</div></div></div>
   ${!g.vowel&&s.id!=='ng'&&opts.vowels!==false?`<div class="vsel" role="group" aria-label="뒤에 오는 모음 고르기"><span>뒤에 오는 모음</span>${['a','i','u','o','eu'].map(v=>`<button type="button" data-v="${v}" aria-label="뒤에 오는 모음 ${hg(11,byId(v).s.vi)}" aria-pressed="${v==='a'}">${hg(CHO[s.id],byId(v).s.vi)}</button>`).join('')}</div>`:''}
   <div class="phs" role="group" aria-label="움직임 단계 — 누르면 그 단계로 가요">${phasesOf(g,s).map((p,i)=>`<button type="button" class="ph" data-i="${i}">${i+1}. ${p.label}</button>`).join('')}</div>
   <div class="ctl"><button type="button" id="aPlay">일시정지</button><button type="button" id="aSlow" aria-pressed="false">느리게</button>
     <span class="lgd"><span><i style="background:var(--air)"></i>바람</span><span><i style="background:var(--voice)"></i>목소리(떨림)</span></span></div>
   <ol class="sr">${phasesOf(g,s).map(p=>`<li>${p.label}</li>`).join('')}</ol>
   <div class="foot">교육용 모형이에요. 내 실제 혀 위치를 잰 것이 아니라 표준 발음의 움직임을 보여줘요.</div>`;
  const A=startAnim(g,s);
  if(opts.vowel&&opts.vowel!=='a'){const vb=container.querySelector(`.vsel button[data-v="${opts.vowel}"]`);if(vb)vb.click()}  // 뒤에 오는 모음을 미리 골라 둠
  if(reduce&&A){const b=container.querySelector('#aPlay');if(b)b.click()}  // 움직임 줄이기 설정이면 멈춘 채로 시작
  return()=>{if(ROOT===container){stopAnim();ROOT=null}container.innerHTML=''};
}
