(() => {
'use strict';
const $ = s => document.querySelector(s);
const view = $('#screen'), nav = $('#apps'), dialog = $('#invite');
const url = new URL(location.href);
const daily = Number(new Date().toISOString().slice(0,10).replaceAll('-',''));
let seed = /^\d{1,9}$/.test(url.searchParams.get('round')) ? Number(url.searchParams.get('round')) : daily;
let app, clues, asked, history, mode, timer, deck, index, score, deadline, locked, answers, result;
const key = 'ark.campus.v1';
let archive = {found:[],best:0};
try {
    const raw = JSON.parse(localStorage.getItem(key));
    if (Array.isArray(raw?.found)) archive.found = [...new Set(raw.found.filter(i=>Number.isInteger(i)&&i>=0&&i<4))];
    if (Number.isInteger(raw?.best)) archive.best = Math.min(8, Math.max(0,raw.best));
} catch {}
function save() {
    $('#collection').textContent = '已解锁结局 '+archive.found.length+' / 4　·　限时最佳 '+archive.best+' / 8';
    try { localStorage.setItem(key,JSON.stringify(archive)); } catch {}
}
const button = (act,text,primary=false) => '<button data-act="'+act+'" class="'+(primary?'primary':'')+'">'+text+'</button>';
const actions = (...items) => '<div class="actions">'+items.join('')+'</div>';
const paper = text => '<div class="paper">'+text+'</div>';
const bubble = (text,mine=false) => '<div class="bubble '+(mine?'mine':'')+'">'+text+'</div>';
const apps = {chat:'私信',ticket:'票夹',call:'通讯录',wallet:'钱包'};
const endings = [
 ['错过的开场','你确认了模拟转账。票夹仍然是空的，对方也没有再回复。','私人收款和官方票夹彼此独立。回到确认前，试试在票夹里查验转赠规则。'],
 ['及时停下','你没有付款，也没拿到门票。室友邀你去看直播。','你保住了预算。还有一件事值得查证，对方真的是室友的朋友吗？'],
 ['查无此票','你找到了矛盾，结束交易并保留了对话。','自己找到的核验渠道揭穿了说法。再去另一个应用找找，还有一条线索。'],
 ['双重证据','你核对了转赠规则，也联系到了室友。社团收到你的提醒，撤下了那条转票帖。','你把交易规则和人物身份分开核实，两条线索相互印证。']
];
function start() {
    document.title='最后一张票 · 反诈方舟';
    clearInterval(timer);
    mode='story'; app='chat'; clues=new Set(); asked=false; history=[]; result=null;
    draw();
}
function remember() { history.push({app,clues:[...clues],asked}); }
function back() {
    const prev=history.pop();
    if (!prev) return start();
    mode='story'; result=null; app=prev.app; clues=new Set(prev.clues); asked=prev.asked; draw();
}
function draw() {
    nav.innerHTML=Object.entries(apps).map(([id,label])=>button(id,label).replace('<button','<button aria-pressed="'+(app===id)+'"')).join('');
    let content='';
    const badge='<small>最后一张票　·　线索 '+clues.size+'/2</small>';
    if(app==='chat') {
        content='<h2>小屿　<small>陌生人私信</small></h2>'+badge+
          bubble('听阿宁说你在找今晚的票？我临时去不了，原价 380 元给你。')+
          (!asked?'<div class="stub"><strong>夜航音乐节　A17</strong><br>东码头　20:00　·　对方发来的票面图</div>':'')+
          (asked ? bubble('怎么把票给我？',true)+bubble('先转给我，我这边再把电子票转进你的票夹。') : bubble('离开场只剩半小时了，你还要吗？'))+
          actions(!asked?button('ask','回复 · 怎么把票给我？',true):'',
            clues.size?button('report','保留对话并提醒社团',true):'',
            button('wallet','查看模拟转账单'),button('leave','结束交流，放弃购票'),
            '<small>可以随时切换下方应用，自行查证。</small>');
    }
    if(app==='ticket') content='<h2>我的票夹</h2>'+badge+paper('<b>夜航音乐节 · 20:00</b>东码头　/　已售罄<hr>我的订单　0 笔<br>待接收转赠　0 张')+
        (clues.has('ticket')?bubble('票务公告：本场实名入场，不支持任何形式的转赠。'):'')+
        actions(!clues.has('ticket')?button('rules','查看本场转赠规则',true):'',button('chat','回到私信'));
    if(app==='call') content='<h2>通讯录</h2>'+badge+paper('<b>阿宁 · 室友</b>已保存的联系人　/　上周通话过')+
        (clues.has('call')?bubble('阿宁 · 已接通')+bubble('我没介绍人卖票呀。刚刚社团群里有人问谁想买票，我只说了你的昵称。'):'')+
        actions(!clues.has('call')?button('dial','拨打已保存的号码',true):'',button('chat','回到私信'));
    if(app==='wallet') content='<h2>转账确认</h2>'+badge+paper('<small>模拟金额</small><h3>¥ 380.00</h3>收款方　小屿（个人）<hr>余额　¥ 2,000.00<br>交易保障　无')+
        '<small>仅模拟剧情选择，不会发起任何真实支付。</small>'+actions(button('chat','先不转，返回私信',true),button('pay','确认模拟转账'));
    view.innerHTML=content;
}
function end(n) {
    mode='ending'; result=n; nav.innerHTML='';
    if(!archive.found.includes(n)) archive.found.push(n);
    save();
    const [title,story,lesson]=endings[n];
    view.innerHTML='<small>结局 0'+(n+1)+'　/　已发现 '+archive.found.length+' 种</small><h3>'+title+'</h3>'+story+
        paper('<b>模拟余额　¥ '+(n===0?'1,620':'2,000')+'</b>'+lesson)+
        '<small>'+endings.map(([name],i)=>archive.found.includes(i)?name:'未解锁').join(' · ')+'</small>'+
        actions(button('back','↶ 回到决定前',true),button('share','邀请好友探索另一种结局'),button('challenge','试试 60 秒挑战'),button('start','重开剧情'));
}
const pool=[
 ['私信','“退款前先把短信验证码告诉我。”',0,'对方在索要验证码。'],
 ['日历','你自己昨天设置的图书馆还书提醒响了。',1,'提醒与自己设置的事项一致。'],
 ['群消息','同学转发一张奖学金获奖名单截图，没写来源。',2,'截图无法确认出处，需要查学校公告。'],
 ['兼职群','“入职前先付解冻费，转给群主个人。”',0,'未入职就要求给个人转账。'],
 ['好友消息','室友发来一句“我换号码了，存一下”。',2,'这句话本身无法确认发送人身份。'],
 ['票夹','你从常用票务应用打开自己的订单，日期、座位与购票记录一致。',1,'自主打开应用且资料一致，当前没有异常信号。'],
 ['游戏交易','“离开平台付保证金，才能拿到账号。”',0,'要求脱离平台并提前付款。'],
 ['校内通知','群里有人说“实验课临时换教室了”。',2,'需要核对任课老师或课程平台的通知。'],
 ['社团群','“想领活动补贴的同学，请把支付密码私发给我。”',0,'发放补贴不需要你的支付密码。'],
 ['校园卡','你刚在食堂消费 12 元，校园卡账单显示同一时间、同一金额。',1,'账单与本人刚完成的操作一致。'],
 ['陌生短信','“你的包裹已到站。”没有其他内容，你最近确实买过东西。',2,'有订单也无法确认这条通知的来源。'],
 ['备忘录','你在本机备忘录中读到自己写的社团排练安排。',1,'内容来自你自己的记录，没有外部请求。']
];
const labels=['存在风险','当前正常','需要核实'];
function lobby(){
    document.title='60 秒辨消息 · 反诈方舟';
    clearInterval(timer); mode='lobby';nav.innerHTML='';
    view.innerHTML='<small>方舟速判　/　同题号 '+seed+'</small><h3>八条消息，几条可信？</h3>'+
      paper('逐条判断，有疑问时可以选“需要核实”。每题 1 分，不扣分。<hr>限时模式从点击开始计时，时间到自动结算。也可以不限时练习。')+
      actions(button('timed','开始 60 秒挑战',true),button('free','不限时练习'),button('start','进入剧情 · 最后一张票'));
}
function begin(timed){
    mode='quiz'; index=score=0;answers=[]; deck=pool.slice(); let x=seed;
    for(let i=deck.length-1;i>0;i--){
        x=(Math.imul(x,1664525)+1013904223)>>>0;
        const j=x%(i+1);
        [deck[i],deck[j]]=[deck[j],deck[i]];
    }
    deck=deck.slice(0,8);
    deadline=timed?Date.now()+60000:null;
    question();
    if(timed) timer=setInterval(tick,200);
}
function tick(){
    if(!deadline||mode!=='quiz') return;
    const left=Math.ceil((deadline-Date.now())/1000);
    if(left<=0) return finish();
    $('#clock').textContent=left+' 秒';
}
function question(){
    locked=false;
    const [from,msg]=deck[index];
    view.innerHTML='<div class="pair"><b>消息 '+(index+1)+' / 8</b><b id="clock">'+(deadline?'':'不限时')+'</b></div><progress max="8" value="'+index+'"></progress>'+
        paper('<small>'+from+'</small><h2>'+msg+'</h2>')+actions(...labels.map((label,i)=>button('a'+i,label)),button('quit','退出挑战'));
    tick();
}
function answer(i){
    if(locked||mode!=='quiz')return;
    if(deadline && Date.now()>=deadline)return finish();
    locked=true; answers.push(i);
    const ok=i===deck[index][2];
    if(ok)score++;
    view.innerHTML='<small>第 '+(index+1)+' 条　·　已得 '+score+' 分</small><h3>'+(ok?'判断正确':'再看一眼')+'</h3>'+
        paper('<b>'+deck[index][1]+'</b>'+labels[deck[index][2]]+' · '+deck[index][3])+
        actions(button('next',index===7?'查看成绩':'下一条',true));
    if(index===7)finish();
}
function finish(){
    clearInterval(timer);mode='score';
    if(deadline)archive.best=Math.max(archive.best,score);
    save();
    view.innerHTML='<small>'+(deadline?'限时挑战':'自由练习')+'　·　同题号 '+seed+'</small><h3>'+score+' / 8　判断正确</h3>已答 '+answers.length+' 条，未答 '+(8-answers.length)+' 条'+
        '<details><summary>查看每条判断和解析</summary>'+deck.map((q,i)=>paper('<b>'+q[1]+'</b>你的选择：'+(labels[answers[i]]||'未答')+'<br>参考：'+labels[q[2]]+'<br>'+q[3])).join('')+'</details>'+
        actions(button('share','邀请好友挑战同一组题',true),button('card','保存成绩卡'),button('new','换一组消息'),button('challenge','再试同一组'),button('start','进入剧情'));
}
function link(){
    if(location.protocol==='file:')return mode==='score'?'同题号 '+seed:'最后一张票';
    const u=new URL(location.pathname,location.origin);
    u.searchParams.set('src','friend');
    if(mode==='score')u.searchParams.set('round',seed);
    return u.href;
}
async function share(){
    const text=mode==='score'?'方舟速判，我答对了 '+score+' / 8 条消息。你能识别几条？':'最后一张票，我解锁了「'+endings[result][0]+'」，你会怎么选？';
    if(location.protocol==='file:'){
        dialog.querySelector('p').textContent='离线预览无法生成公网链接。部署后可邀请好友。';
        dialog.querySelector('input').value=link();
        dialog.querySelector('[data-act=copy]').textContent='复制题号或标题';
        dialog.showModal();return;
    }
    if(navigator.share){
        try {await navigator.share({title:'反诈方舟',text,url:link()});return;}catch(e){if(e.name==='AbortError')return;}
    }
    dialog.querySelector('input').value=link();
    dialog.querySelector('p').textContent=text;
    dialog.querySelector('[data-act=copy]').textContent='复制链接';
    dialog.showModal();
}
function card(){
    const c=document.createElement('canvas');c.width=900;c.height=1120;
    const ctx=c.getContext('2d');
    ctx.fillStyle='#10353f';ctx.fillRect(0,0,900,1120);
    ctx.fillStyle='#fa895e';ctx.beginPath();ctx.arc(770,80,185,0,2*Math.PI);ctx.fill();
    function line(s,y,size,color='#fff4d6'){
        ctx.fillStyle=color;ctx.font='bold '+size+'px sans-serif';ctx.fillText(s,68,y,760);
    }
    line('反诈方舟   /   校园速判',115,35);line('八条消息，几条可信？',365,60);
    line(score+' / 8',603,176,'#a1efd5');line((deadline?'60 秒挑战':'自由练习')+'   ·   同题号 '+seed,715,40);
    line('八条消息，你会怎么选？',945,38);line(link(),1020,24,'#a1efd5');
    const a=document.createElement('a');a.href=c.toDataURL();a.download='方舟速判-'+seed+'.png';a.click();
}
document.addEventListener('click',async e=>{
    const act=e.target.closest('[data-act]')?.dataset.act;
    if(!act)return;
    if(Object.hasOwn(apps,act)){app=act;draw();return;}
    if(/^a[012]$/.test(act))return answer(Number(act[1]));
    switch(act){
        case 'ask':asked=true;draw();break;
        case 'rules':case 'dial':clues.add(app);draw();break;
        case 'pay':case 'leave':case 'report':remember();end(act==='pay'?0:act==='leave'?1:clues.size+1);break;
        case 'back':back();break;
        case 'start':start();break;
        case 'challenge':case 'quit':lobby();break;
        case 'new':seed=(seed+1)%1000000000;lobby();break;
        case 'free':case 'timed':begin(act==='timed');break;
        case 'next':if(mode==='quiz'&&locked){index++;question();}break;
        case 'share':share();break;
        case 'card':card();break;
        case 'close':dialog.close();break;
        case 'copy':
            try{await navigator.clipboard.writeText(link());e.target.textContent='已复制';}
            catch{dialog.querySelector('input').select();e.target.textContent='请手动复制';}
    }
});
save();
if(url.searchParams.has('round')||url.searchParams.get('play')==='quick')lobby();else start();
})();
