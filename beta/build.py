"""Generate beta-only client/HTML from canonical sources without editing them."""
from pathlib import Path
import re
import subprocess
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VERSION = '0.23.1'

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Canonical source changed: ' + old[:90])
    return text.replace(old, new, 1)

def build():
    subprocess.run(['node', str(HERE / 'plan-layout.cjs')], check=True, cwd=ROOT)
    html = (ROOT / 'realms.html').read_text()
    core = (ROOT / 'realms-core.js').read_text()
    skill = core[core.index('    skill(){'):core.index('    dash(', core.index('    skill(){'))]
    skill = skill.replace('skill(){', 'skill(){this.faceAim();', 1)
    skill = re.sub(r'angle=target\?Math.atan2\(target.y-s.y,target.x-s.x\):Math.atan2\(this.facing.y,this.facing.x\)', 'angle=Math.atan2(this.facing.y,this.facing.x)', skill)
    skill = skill.replace('const x=target?.x||s.x+Math.cos(angle)*160,y=target?.y||s.y+Math.sin(angle)*160', 'const x=this.aimPoint(f.range+60).x,y=this.aimPoint(f.range+60).y')
    skill = skill.replace('S.info(', 'R.skillInfo(').replace('FAMILIES[', 'R.FAMILIES[').replace('attack(s)', 'R.attack(s)').replace('maxHp(s)', 'R.maxHp(s)').replace('!lineBlocked(', '!R.lineBlocked(')
    (HERE / 'skills.js').write_text("/* Generated canonical skills with beta manual aim. */\n(function(root){const R=root.BrukRealms;root.HoMoWFull.World.prototype.skill="+skill.strip().replace('skill(){','function(){',1)+";const originalSkill=root.HoMoWFull.World.prototype.skill;root.HoMoWFull.World.prototype.skill=function(){const k=R.skillInfo(this.state);this.manualArea=k.id==='quake'||k.id==='nova'||k.id==='standard'&&['sword','axe'].includes(this.state.weaponKind);try{return originalSkill.call(this);}finally{this.manualArea=false;}};root.HoMoWFull.World.prototype.extraSkill=function(){this.faceAim();return root.BrukSkills.create(R).perform(this,{attack:R.attack,maxHp:R.maxHp},{targets:r=>this.closest(r),position:()=>this.aimPoint(450),hit:(m,n)=>this.hitMonster(m,n,'ability'),slow:(m,n)=>m.slow=n,dot:(m,n)=>{m.burn=3;m.burnTick=0;m.burnPower=n;}});};})(window);\n")
    # Every canonical asset stays in its original directory, including CSS URLs.
    html = re.sub(r'(src|href)="(?!https?:|#)([^"\s]+)"', lambda m: m[1]+'="../'+m[2]+'"', html)
    html = re.sub(r'<script src="../(?:cloud-guard|achievement-events|homow-cloud|homow-online)\.js[^>]*></script>', '', html)
    html = re.sub(r'(<script src="../realms-evolution\.js[^"]*"></script>)', r'\1<script src="village-data.js?v='+VERSION+'"></script><script src="maze-data.js?v='+VERSION+'"></script><script src="resource-layout.js?v='+VERSION+'"></script><script src="geography.js?v='+VERSION+'"></script>', html)
    beta_core = core.replace("require('./realms-", "require('../realms-")
    beta_core = replace_once(beta_core, "  const RADIUS=", "  const P=typeof module==='object'&&module.exports?require('./progression.js'):window.HoMoWProgression;\n  const RADIUS=")
    beta_core = replace_once(beta_core, "rankCost=rank=>1+Math.floor(rank/2)", "rankCost=()=>1")
    beta_core = replace_once(beta_core, "if(blocked(s.x,s.y)||personalBlocked(s,s.x,s.y)){s.x=SPAWN.x;s.y=SPAWN.y;}", """if(blocked(s.x,s.y)||personalBlocked(s,s.x,s.y)){
const origin={x:s.x,y:s.y},cluster=D.clusterOf(origin);let found=false;
outer:for(let radius=25;radius<=600;radius+=25)for(let i=0;i<32;i++){
const x=origin.x+Math.cos(i*Math.PI/16)*radius,y=origin.y+Math.sin(i*Math.PI/16)*radius;
if(D.clusterOf({x,y})===cluster&&!blocked(x,y)&&!personalBlocked(s,x,y)&&!X.blocked({expeditions:{run:raw.expeditions?.run}},x,y)){s.x=x;s.y=y;found=true;break outer;}}
if(!found){s.x=SPAWN.x;s.y=SPAWN.y;}}""")
    beta_core = replace_once(beta_core, "xpGoal=s=>Math.max(45,Math.round(80*Math.pow(s.level,1.22)))", "xpGoal=P.goal")
    start = beta_core.index('  function monsterXp(')
    end = beta_core.index('  const monsterDamage', start)
    beta_core = beta_core[:start] + "  const monsterXp=(s,type)=>P.reward(s,TYPES[type]);\n" + beta_core[end:]
    beta_core = replace_once(beta_core, "s.xp=Math.min(s.xp,xpGoal(s)-1);s.hp=Number.isFinite", "P.restore(s,raw);s.hp=Number.isFinite")
    start = beta_core.index('    gainXp(amount)')
    end = beta_core.index('    gainMastery', start)
    beta_core = beta_core[:start] + "    gainXp(amount){return P.apply(this,amount,maxHp); }\n" + beta_core[end:]
    beta_core = replace_once(beta_core, "this.state.monolithAwakened=true;", "this.state.monolithAwakened=true;P.apply(this,0,maxHp,true);")
    beta_core = replace_once(beta_core, "const xp=this.gainXp(xpOverride??Math.round(monsterXp(this.state,m.type)*xpFraction));", "const base=xpOverride??Math.round(monsterXp(this.state,m.type)*xpFraction),xp=this.gainXp(base);")
    beta_core = replace_once(beta_core, "Math.round(xp*.8)", "Math.round(base*.8)")
    beta_core = replace_once(beta_core, "this.gainXp(8);", "this.gainXp(12+offer.tier*8);")
    beta_core = replace_once(beta_core, "this.gainXp(3*batch)", "this.gainXp(Math.max(3,Math.round(r.xp/2))*batch)")
    # All paid ranks and points use a single one-point price.
    beta_core = replace_once(beta_core, "remaining=t.max-current,points=", "remaining=Math.max(0,t.max-E.talent(s,id)),points=")
    beta_core = replace_once(beta_core, "!t.parent||s.talents[t.parent]>0", "!t.parent||E.talent(s,t.parent)>0")
    beta_core = replace_once(beta_core, "if(t.parent&&!s.talents[t.parent])", "if(t.parent&&!s.talents[t.parent]&&!integer(raw.fame?.[t.parent]?.rank))")
    beta_core = beta_core.replace('this.state.talents.leech', "E.talent(this.state,'leech')").replace('this.state.talents.recovery', "E.talent(this.state,'recovery')")
    beta_core = replace_once(beta_core, '  const {WIDTH', "  D={...D,APPEARANCE:{...D.APPEARANCE,model:{male:'Чоловіча',female:'Жіноча'}}};\n  const {WIDTH")
    beta_core = replace_once(beta_core, "s.appearance=L.appearance(raw.appearance);","s.appearance=L.appearance(raw.appearance);s.appearance.model||='male';")
    beta_core = replace_once(beta_core, 'cost:Math.round(100*(tier+1)**2*level)', 'cost:25*(tier+1)*level,silverOnly:1500*(tier+1)**2*level')
    beta_core = replace_once(beta_core, 'enchant(slot,kind){', "enchant(slot,kind,payment='materials'){")
    beta_core = replace_once(beta_core, "if(this.state.silver<o.cost||!this.canConsume(o.input))", "if(!['silver','materials'].includes(payment))return {ok:false,message:'Невідомий спосіб оплати.'};const useItems=payment==='materials',price=useItems?o.cost:o.silverOnly;if(this.state.silver<price||(useItems&&!this.canConsume(o.input)))")
    beta_core = replace_once(beta_core, 'this.state.silver-=o.cost;this.consume(o.input);', 'this.state.silver-=price;if(useItems)this.consume(o.input);')
    (HERE / 'core.js').write_text("// Generated by beta/build.py from realms-core.js.\n"+beta_core.rstrip()+'\n')
    html = re.sub(r'<script src="../realms-core\.js[^"]*"></script>', '<script src="progression.js?v='+VERSION+'"></script><script src="core.js?v='+VERSION+'"></script>', html)
    html = re.sub(r'src="../realms-destiny\.js[^"]*"', 'src="destiny.js?v='+VERSION+'"', html)
    (HERE / 'destiny.js').write_text((HERE / 'destiny-source.js').read_text())
    html = re.sub(r'src="../realms-ui\.js[^"]*"', 'src="client.js?v='+VERSION+'"', html)
    html = re.sub(r'src="../homow-options\.js[^"]*"', 'src="options.js?v='+VERSION+'"', html)
    options = (ROOT / 'homow-options.js').read_text().replace("KEY='homow_options_v1'", "KEY='homow_beta_options_v1'").replace("['uk','en','de','pt'].includes(r.locale)", "r.locale==='uk'")
    (HERE / 'options.js').write_text(options)
    community = (ROOT / 'homow-community.js').read_text()
    community = replace_once(community, "session:'Нон-стоп · секунди'", "session:'Нон-стоп · час'")
    community = replace_once(community, 'function drawBoard(){', '''const timePlural=new Intl.PluralRules('uk-UA');
function sessionTime(value){let minutes=Math.floor(Math.max(0,Number(value)||0)/60);if(!minutes)return 'менше хвилини';const parts=[];
for(const [size,words]of [[1440,{one:'день',few:'дні',many:'днів'}],[60,{one:'година',few:'години',many:'годин'}],[1,{one:'хвилина',few:'хвилини',many:'хвилин'}]]){const n=Math.floor(minutes/size);minutes%=size;if(n)parts.push(n.toLocaleString('uk-UA')+' '+words[timePlural.select(n)]);}return parts.join(' ');}
function drawBoard(){''')
    community = replace_once(community, "el('b',Number(r.value).toLocaleString('uk-UA'))", "el('b',category==='session'?sessionTime(r.value):Number(r.value).toLocaleString('uk-UA'))")
    (HERE / 'community.js').write_text(community)
    html = re.sub(r'src="../homow-community\.js[^"]*"', 'src="community.js?v='+VERSION+'"', html)
    atlas = (HERE / 'atlas-source.js').read_text()
    footer = "c.restore();c.fillStyle='#152324dc';c.fillRect(0,bh-16,bw,16);c.fillStyle='#f1dfb0';c.font='9px system-ui';c.textAlign='center';c.fillText(dungeon?dungeon.name:cluster.name+' · T'+cluster.tier,bw/2,bh-5);"
    atlas = atlas.replace(footer, 'c.restore();')
    (HERE / 'atlas.js').write_text(atlas)
    html = re.sub(r'src="../homow-atlas\.js[^"]*"', 'src="atlas.js?v='+VERSION+'"', html)
    panels = (ROOT / 'realms-panels.js').read_text()
    panels = replace_once(panels, "if(townTab==='quartermaster'){", "if(townTab==='quartermaster'){root.append(el('h3','market-section-title','Місце відродження'),el('p','','Прив’язано: '+world.homeName()),button('Прив’язати до цього поселення',()=>result(()=>world.bindHome()),s.homeTown===(R.inCity(s.x,s.y)?'city':'village')));")
    panels = replace_once(panels, "if(o&&!o.complete){card.append(description(Object.entries(o.input)", "if(o&&!o.complete){if(!o.available)card.append(description('Для цього рангу потрібна міська рунна майстерня.'));else if(world.state.silver<o.cost)card.append(description('Бракує срібла: '+(o.cost-world.state.silver)));card.append(description(Object.entries(o.input)")
    panels = replace_once(panels, "R.RESOURCES[key].name+' ×'+n).join(' · ')));const b=button('Зачарувати", "R.RESOURCES[key].name+' '+(world.state.resources[key]+world.state.bank[key])+'/'+n).join(' · ')));const b=button('Зачарувати")
    panels = replace_once(panels, "inventorySlot='variant';", "inventorySlot='variant',stockQuery='',stockCategory='all',stockAvailable=false;const stockOpen=new Map(),stockChoice=new Map(),stockTiers=new Map();")
    panels = replace_once(panels, "tools:'Інструменти'", "tools:'Інструменти',recipes:'Матеріали',potions:'Зілля',mounts:'Скакуни'")
    panels = replace_once(panels, '    function itemCard(', '''    function stockGroup(key,name,icon,slot,entries){
      const group=el('details','stock-group'),summary=el('summary','stock-summary'),copy=el('span',''),body=el('div','stock-detail');
      group.dataset.stockGroup=key;group.dataset.stockCategory=slot;group.dataset.stockName=[name,...entries.map(e=>e.name)].join(' ');
      group.dataset.stockAvailable=String(entries.some(e=>e.card.querySelector('button:not(:disabled)')));
      summary.append(art(icon),copy);copy.append(el('strong','',name),el('small','','Варіант, тир і характеристики'));group.append(summary,body);
      summary.onclick=()=>stockOpen.set(key,!group.open);
      const selected=entries.find(e=>e.id===stockChoice.get(key))||entries[0];
      if(entries.length>1){const label=el('label','stock-select','Варіант / тир'),select=el('select');select.dataset.stockVariant=key;select.setAttribute('aria-label','Варіант: '+name);
        for(const entry of entries){const option=el('option','',entry.name);option.value=entry.id;select.append(option);}select.value=selected.id;
        select.onchange=()=>{stockChoice.set(key,select.value);refresh();};label.append(select);body.append(label);
      }
      for(const entry of entries)delete entry.card.dataset.stockCategory;
      body.append(selected.card);group.toggleAttribute('open',stockOpen.get(key)||false);
      group.addEventListener('toggle',()=>{if(group.isConnected)stockOpen.set(key,group.open);});return group;
    }
    function stockKey(slot,kind){return slot==='variant'?R.VARIANTS[kind].family:slot==='outfit'?R.OUTFITS[kind].slot:kind;}
    function groupGear(grid,slot,list,forge,enchant=false){
      const groups=new Map();for(const kind of list){const key=stockKey(slot,kind);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(kind);}
      for(const [key,kinds]of groups){const first=catalogs[slot][kinds[0]],name=slot==='variant'?R.FAMILIES[key].name:slot==='outfit'?{head:'Шоломи',feet:'Взуття',cloak:'Плащі'}[key]:first.name;
        const entries=kinds.map(kind=>({id:kind,name:catalogs[slot][kind].name,card:enchant?enchantCard(slot,kind):itemCard(slot,kind,forge)}));
        grid.append(stockGroup(townTab+':'+workshopMode+':'+slot+':'+key,name,slot==='variant'?key:slot==='outfit'?kinds[0]:first.icon||key,slot,entries));
      }
    }
    function resourceGroup(id){const r=R.RESOURCES[id];return r?.family?r.family+(id.endsWith('_refined')?'_refined':''):id;}
    function groupResources(grid,entries,slot){const groups=new Map();for(const entry of entries){const key=resourceGroup(entry.id);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(entry);}
      for(const [key,list]of groups){const first=list[0],r=R.RESOURCES[first.id],name=r?r.name.split(' · ')[0]:first.name;grid.append(stockGroup(townTab+':'+slot+':'+key,name,r?.family==='ore'?'iron':r?.family||first.id,slot,list));}
    }
    function itemCard(''')
    panels = replace_once(panels, 'offer=R.gearOffer(s,slot,kind),owned=mapFor(slot)[kind],', "owned=mapFor(slot)[kind],next=R.gearOffer(s,slot,kind),tier=inventoryOnly?owned:(stockTiers.get(slot+':'+kind)??Math.min(next.tier,next.max)),mapName={variant:'variantArsenal',outfit:'outfitLevels',armor:'wardrobe',support:'supports',extra:'extras'}[slot],offer=R.gearOffer({...s,[mapName]:{...mapFor(slot),[kind]:tier-1}},slot,kind),")
    panels = replace_once(panels, "head.append(art(['variant','outfit']", "card.dataset.stockCategory=slot;card.dataset.stockName=item.name;head.append(art(['variant','outfit']")
    panels = replace_once(panels, '?kind:item.icon||kind,owned)', '?kind:item.icon||kind,tier)')
    panels = replace_once(panels, 'card.append(head,description(item.description||item.role));', '''card.append(head,description(item.description||item.role));
      if(!inventoryOnly){const label=el('label','stock-select','Тир спорядження'),select=el('select');select.dataset.stockTier=slot+':'+kind;select.setAttribute('aria-label','Тир: '+item.name);
        for(let t=0;t<=next.max;t++){const option=el('option','',`T${t}`+(t===owned?' · у колекції':t===next.tier?' · наступний':''));option.value=String(t);select.append(option);}select.value=String(tier);
        select.onchange=()=>{stockTiers.set(slot+':'+kind,Number(select.value));refresh();};label.append(select);card.append(label);
      }
      card.append(el('strong','stock-stat-title',`Характеристики · T${tier}.${R.enchantLevel(s,slot,kind)}`));''')
    panels = replace_once(panels, 'Math.max(0,owned)).toFixed(1)', 'tier).toFixed(1)')
    panels = replace_once(panels, "if(slot==='support'&&!R.offhandActive(s))", '''if(slot==='variant'){const preview={...s,weaponKind:item.family,weaponVariant:kind,weapon:tier};card.append(description(`Шкода персонажа: ${R.attack(preview)} · дальність: ${R.weaponRange(preview).toFixed(0)} · інтервал: ${R.attackInterval(preview).toFixed(2)} с`));}
      if(slot==='armor')card.append(description('Здоров’я від броні: +'+(tier*item.hp+R.enchantLevel(s,slot,kind)*18)));
      if(slot==='outfit'){const factor=(tier+1)*(1+R.enchantLevel(s,slot,kind)*.08);for(const [key,label]of Object.entries({hp:'Здоров’я',mana:'Мана',speed:'Швидкість',damage:'Шкода',crit:'Критичний удар',dodge:'Ухилення'}))if(item[key])card.append(description(label+': +'+(key==='hp'||key==='mana'?(item[key]*factor).toFixed(0):(item[key]*factor*100).toFixed(1)+'%')));}
      if(slot==='support')card.append(description(kind==='shield'?'Захист: '+R.itemProtection(slot,kind,tier).toFixed(1)+'%':kind==='focus'?`Магічна шкода: +${tier*5}% · мана: +${tier*12}`:`Швидкість атак: +${tier*4}%`));
      if(slot==='extra')card.append(description(kind==='bag'?`Місткість: +${tier*50}`:kind==='boots'?`Рух: +${tier*4}% · здоров’я: +${tier*5}`:`Мана: +${tier*12} · досвід: +${tier*3}%`));
      if(slot==='support'&&!R.offhandActive(s))''')
    panels = replace_once(panels, "if(offer.complete)card.append", "if(next.complete)card.append")
    panels = replace_once(panels, '`Наступний · T${offer.tier}`', '`Обраний · T${offer.tier}`')
    panels = replace_once(panels, "if(!offer.available)card.append(el('small','locked-reason',offer.reason));", "if(tier!==next.tier)card.append(el('small','locked-reason',tier<=owned?'Цей тир уже у колекції.':'Покращення послідовне: спочатку T'+next.tier));else if(!offer.available)card.append(el('small','locked-reason',offer.reason));else if(s.silver<(forge?offer.fee:offer.cost))card.append(el('small','locked-reason','Бракує срібла: '+((forge?offer.fee:offer.cost)-s.silver)));")
    panels = replace_once(panels, "()=>result(()=>world.buyGear(slot,kind,forge)),!offer.available", "()=>{if(tier!==R.gearOffer(world.state,slot,kind).tier)return;stockTiers.delete(slot+':'+kind);result(()=>world.buyGear(slot,kind,forge));},tier!==next.tier||!offer.available")
    panels = replace_once(panels, "if(slot!=='extra'&&owned>=0)", "if(slot!=='extra'&&owned>=0&&tier===owned)")
    panels = replace_once(panels, 'grid.append(card);}root.append(grid);}\n    function materials', "grid.append(stockGroup(townTab+':tools:'+kind,item.name,kind,'tools',[{id:kind,name:item.name,card}]));}root.append(grid);}\n    function materials")
    panels = replace_once(panels, 'const grid=el(\'div\',\'recipe-grid\');for(const [id,r]', "const grid=el('div','recipe-grid'),entries=[];for(const [id,r]")
    panels = replace_once(panels, 'grid.append(card);}root.append(grid);}\n    function amount', "entries.push({id,name:r.name,card});}groupResources(grid,entries,'recipes');root.append(grid);}\n    function amount")
    panels = replace_once(panels, "for(const kind of list)grid.append(itemCard(slot,kind,workshopMode==='craft'));", "groupGear(grid,slot,list,workshopMode==='craft');")
    start = panels.index('    function enchanting(')
    end = panels.index('    function selling(', start)
    enchanting = panels[start:end]
    card_start = enchanting.index('const card=itemCard(')
    card_end = enchanting.index('grid.append(card);', card_start)
    enchant_card = enchanting[card_start:card_end]
    panels = panels[:start]+"    function enchantCard(slot,kind){"+enchant_card+"return card;}\n    function enchanting(root){root.append(description('Зачарування незалежне від тиру. Успіх гарантований, речі не зникають.'));const grid=el('div','gear-grid');for(const slot of Object.keys(catalogs)){const list=Object.keys(catalogs[slot]).filter(kind=>mapFor(slot)[kind]>=0);groupGear(grid,slot,list,false,true);}if(!grid.children.length)root.append(description('Спочатку придбай спорядження у майстра.'));root.append(grid);}\n"+panels[end:]
    panels = replace_once(panels, "if(window.HoMoWProfile)window.HoMoWProfile.potions(root,world,result);", "potions(root);")
    panels = replace_once(panels, "root.append(button((s.mounts[id]?'✓ ':'')+m.name+' · '+m.hp+' HP · ×'+m.speed+' · ◈ '+m.cost,()=>result(()=>world.buyMount(id)),s.mounts[id]||s.silver<m.cost));", "{const card=el('article','gear-card');card.append(description(m.hp+' HP · швидкість ×'+m.speed+' · захист '+m.protection+'%'),button((s.mounts[id]?'✓ Придбано':'Придбати')+' · ◈ '+m.cost,()=>result(()=>world.buyMount(id)),s.mounts[id]||s.silver<m.cost));root.append(stockGroup(townTab+':mounts:'+id,m.name,'mount_'+id,'mounts',[{id,name:m.name,card}]));}")
    start = panels.index('    function tools(')
    end = panels.index('    function materials(', start)
    panels = panels[:start]+'''    function tools(root){const grid=el('div','gear-grid');for(const [kind,item]of Object.entries(R.TOOLS)){
      const current=world.state.tools[kind],tier=stockTiers.get('tool:'+kind)??Math.min(current+1,8),cost=tier===0?0:([130,420,1150][tier-1]??Math.round(1150*Math.pow(1.7,tier-3))),card=el('article','gear-card'),head=el('div','gear-card-head'),copy=el('div','');
      head.append(art(kind,tier),copy);copy.append(el('small','',`У КОЛЕКЦІЇ · T${current}`),el('h3','',item.name));card.append(head,description(item.description));
      const label=el('label','stock-select','Тир інструмента'),select=el('select');select.dataset.stockTier='tool:'+kind;select.setAttribute('aria-label','Тир: '+item.name);
      for(let t=0;t<=8;t++){const option=el('option','',`T${t}`+(t===current?' · у колекції':t===current+1?' · наступний':''));option.value=String(t);select.append(option);}select.value=String(tier);select.onchange=()=>{stockTiers.set('tool:'+kind,Number(select.value));refresh();};label.append(select);card.append(label,description(`Ранг T${tier} · ресурси до T${Math.min(8,tier+1)}`));
      if(tier!==current+1&&current<8)card.append(el('small','locked-reason',tier<=current?'Цей тир уже відкрито.':'Покращення послідовне: спочатку T'+(current+1)));
      const b=button(current===8?'Максимум':`Поліпшити до T${tier} · ◈ ${cost}`,()=>{if(tier!==world.state.tools[kind]+1)return;stockTiers.delete('tool:'+kind);result(()=>world.upgradeTool(kind));},current===8||tier!==current+1||world.state.silver<cost);b.dataset.tool=kind;card.append(b);grid.append(stockGroup(townTab+':tools:'+kind,item.name,kind,'tools',[{id:kind,name:item.name,card}]));
    }root.append(grid);}
'''+panels[end:]
    panels = replace_once(panels, "mounts:'Скакуни'", "mounts:'Скакуни',storage:'Сховище',conversion:'Матеріали для кузні'")
    panels = replace_once(panels, "const list=el('div','resource-list');for(const [id,r] of Object.entries(R.RESOURCES)){if(!s.bank[id]", "const list=el('div','gear-grid'),entries=[];for(const [id,r] of Object.entries(R.RESOURCES)){if(!s.bank[id]")
    panels = replace_once(panels, "row.append(resourceArt(id),copy,b);list.append(row);", "row.append(resourceArt(id),copy,b);entries.push({id,name:r.name,card:row});")
    panels = replace_once(panels, "if(!list.children.length)list.append(description('Сховище поки порожнє.", "groupResources(list,entries,'storage');if(!list.children.length)list.append(description('Сховище поки порожнє.")
    panels = replace_once(panels, "root.append(button('Зілля здоров’я · ◈ 35',()=>result(()=>world.buy('potion')),s.silver<35||s.potions>=R.STACK_SIZE));", "{const card=el('article','potion-card');card.append(description('Дорожнє зілля здоров’я · окремий запас'),button('Придбати · ◈ 35',()=>result(()=>world.buy('potion')),s.silver<35||s.potions>=R.STACK_SIZE));root.append(stockGroup(townTab+':potions:legacy','Дорожнє зілля','potion','potions',[{id:'legacy',name:'Дорожнє зілля',card}]));}")
    panels = replace_once(panels, "for(const [id,r] of Object.entries(R.RESOURCES))if(id.endsWith('_refined')&&s.bank[id])root.append(button('Матеріал для кузні: '+r.name+' ×1',()=>result(()=>world.convertMaterial(id,1))));", "const grid=el('div','gear-grid'),entries=[];for(const [id,r]of Object.entries(R.RESOURCES))if(id.endsWith('_refined')&&s.bank[id]){const card=el('article','recipe-card');card.append(description(r.name+' · у сховищі '+s.bank[id]),button('Матеріал для кузні · ×1',()=>result(()=>world.convertMaterial(id,1))));entries.push({id,name:r.name,card});}groupResources(grid,entries,'conversion');root.append(grid);")
    panels = replace_once(panels, '    function selling(', '''    function potions(root){const s=world.state,grid=el('div','gear-grid'),groups=new Map();for(const p of Object.values(R.POTIONS)){if(!groups.has(p.kind))groups.set(p.kind,[]);const card=el('article','potion-card');card.append(el('h3','',p.name),description(p.description),description(['health','energy'].includes(p.kind)?'Відновлення: +'+p.power:`Ефект: +${Math.round(p.power*100)}% · ${p.duration} с`),el('small','',`У сумці: ${s.consumables[p.id]||0}`));
        const mats=el('div','recipe-materials');for(const [id,n]of Object.entries(p.input))mats.append(el('span',s.resources[id]+s.bank[id]>=n?'':'missing',R.RESOURCES[id].name+' '+(s.resources[id]+s.bank[id])+'/'+n));card.append(mats);
        card.append(button('Придбати · ◈ '+p.price,()=>result(()=>world.buyPotion(p.id,1)),s.silver<p.price||s.consumables[p.id]>=R.STACK_SIZE),button('Зварити',()=>result(()=>world.craftPotion(p.id,1)),!world.canConsume(p.input)||s.consumables[p.id]>=R.STACK_SIZE),button(s.potionSlot===p.id?'На Q':'У слот Q',()=>result(()=>world.selectPotion(p.id)),s.potionSlot===p.id));groups.get(p.kind).push({id:p.id,name:p.name,card});
      }for(const [kind,entries]of groups)grid.append(stockGroup(townTab+':potions:'+kind,entries[0].name.split(' · ')[0],'potion','potions',entries));root.append(grid);
    }
    function selling(''')
    panels = replace_once(panels, "root.scrollTop=scroll;}",  """if(root.querySelector('[data-stock-category]')){
const bar=el('div','shop-toolbar'),search=el('input'),select=el('select'),label=el('label'),available=el('input'),count=el('small','shop-filter-count');search.type='search';search.placeholder='Пошук спорядження';search.value=stockQuery;search.setAttribute('aria-label','Пошук у майстра');
const present=new Set([...root.querySelectorAll('[data-stock-category]')].map(card=>card.dataset.stockCategory));for(const [id,name]of Object.entries({all:'Усі категорії',...categories})){if(id!=='all'&&!present.has(id))continue;const option=el('option','',name);option.value=id;select.append(option);}if(!present.has(stockCategory))stockCategory='all';select.value=stockCategory;select.setAttribute('aria-label','Категорія спорядження');available.type='checkbox';available.checked=stockAvailable;label.append(available,document.createTextNode('Доступні дії'));
const apply=()=>{stockQuery=search.value;stockCategory=select.value;stockAvailable=available.checked;const q=stockQuery.trim().toLocaleLowerCase('uk-UA');let shown=0,total=0;for(const card of root.querySelectorAll('[data-stock-category]')){total++;const active=card.dataset.stockAvailable==='true';const visible=(!q||card.dataset.stockName.toLocaleLowerCase('uk-UA').includes(q))&&(stockCategory==='all'||stockCategory===card.dataset.stockCategory)&&(!stockAvailable||active);card.hidden=!visible;if(visible)shown++;}for(const grid of root.querySelectorAll('.gear-grid')){grid.hidden=![...grid.children].some(card=>!card.hidden);if(grid.previousElementSibling?.classList.contains('market-section-title'))grid.previousElementSibling.hidden=grid.hidden;}count.textContent=shown+' / '+total+' предметів';};search.oninput=select.onchange=available.onchange=apply;bar.append(search,select,label,count);root.prepend(bar);apply();
}root.scrollTop=scroll;}""")
    panels = replace_once(panels,"b.dataset.enchant=slot+':'+kind;card.append(b);","b.dataset.enchant=slot+':'+kind;b.textContent='Матеріали + '+o.cost.toLocaleString('uk-UA')+' срібла';const cash=button('Лише срібло · '+o.silverOnly.toLocaleString('uk-UA'),()=>result(()=>world.enchant(slot,kind,'silver')),!o.available||world.state.silver<o.silverOnly);card.append(b,cash);")
    (HERE / 'panels.js').write_text(panels.rstrip()+'\n')
    html = re.sub(r'src="../realms-panels\.js[^"]*"', 'src="panels.js?v='+VERSION+'"', html)
    inns = (ROOT / 'homow-expeditions.js').read_text()
    inns = replace_once(inns, "if(inn){const fee", "if(inn){dialog.append(el('p','Місце відродження: '+world.homeName()),button('Прив’язати відродження тут',()=>action('bindHome'),s.homeTown==='city'));const fee")
    (HERE / 'expeditions.js').write_text(inns)
    html = re.sub(r'src="../homow-expeditions\.js[^"]*"', 'src="expeditions.js?v='+VERSION+'"', html)
    html = replace_once(html, '<canvas id="worldMap"', '<p class="panel-caption">◆ Фіолетовий ромб — зачарування. Підійди до майстра рун і натисни E.</p><canvas id="worldMap"')
    html = replace_once(html, '<span id="heroXpFill"></span>', '<span id="heroXpFill"></span><small id="betaXpReadout"></small>')
    html = html.replace('<head>', '<head><script src="asset-paths.js?v='+VERSION+'"></script>')
    music = (ROOT / 'homow-music.js').read_text().replace(':track.src;', ':window.HoMoWBetaAsset(track.src);').replace("O.set({score:5,volume:.05,music:true});", "").replace('audio.volume=.05','audio.volume=O.get().volume').replace('if(audio)audio.volume=.05','if(audio)audio.volume=O.get().volume')
    (HERE / 'music.js').write_text(music)
    html = re.sub(r'src="../homow-music\.js[^"]*"', 'src="music.js?v='+VERSION+'"', html)
    html = re.sub(r'src="../release\.js[^"]*"', 'src="release.js?v='+VERSION+'"', html)
    (HERE / 'release.js').write_text("window.BrukRelease=Object.freeze({version:'"+VERSION+"',date:'2026-11-29',name:'3D-бета'});document.querySelectorAll('[data-game-version]').forEach(el=>el.textContent='v"+VERSION+" · БЕТА');document.title='HoMoW · 3D-бета "+VERSION+"';\n")
    inventory = (ROOT / 'homow-inventory.js').read_text()
    start = inventory.index('function preview(')
    end = inventory.index('function change(', start)
    inventory = inventory[:start] + "function preview(parent,appearance=world.state.appearance,body=false){window.HoMoWPortrait(parent,world,appearance,null,body); }\n" + inventory[end:]
    inventory = inventory.replace("!world.nearCamp()||world.state.silver<m.cost", "!R.serviceAllowed(world,'buyMount')||world.state.silver<m.cost")
    inventory = inventory.replace('art.innerHTML=mountIcon(id);', 'window.HoMoWPortrait(art,world,world.state.appearance,id);')
    inventory = inventory.replace("const owned=world.state.mounts[id],card=", "const owned=world.state.mounts[id],card=")
    inventory = inventory.replace("card.dataset.mountId=id;", "if(!owned)card.append(el('small','mount-status',!R.serviceAllowed(world,'buyMount')?'Підійди до інтенданта · скакуни та припаси':world.state.silver<m.cost?'Бракує срібла: '+(m.cost-world.state.silver).toLocaleString('uk-UA'):'Доступний для придбання'));card.dataset.mountId=id;")
    inventory = replace_once(inventory, "preview(figure,draft);const controls", "let equipped=false;const paint=()=>{figure.replaceChildren();preview(figure,draft,!equipped);};paint();const controls")
    inventory = replace_once(inventory, "figure.replaceChildren();preview(figure,draft);", "paint();")
    inventory = replace_once(inventory, "controls.append(btn('Зберегти вигляд'", "const gear=btn('Показати спорядження',()=>{equipped=!equipped;gear.setAttribute('aria-pressed',String(equipped));paint();});gear.setAttribute('aria-pressed','false');controls.append(gear,btn('Зберегти вигляд'")
    inventory = replace_once(inventory, "b.dataset.slotIndex=String(index);if(item)", "b.dataset.slotIndex=String(index);b.setAttribute('aria-label',item?item.name+(item.quantity>1?' · '+item.quantity:''):'Порожня комірка '+(Number(index)+1));if(item)")
    inventory = replace_once(inventory, "root.append(columns);const detail", """root.append(columns);
const toolbar=el('div','pack-toolbar'),search=el('input'),filter=el('select'),count=el('small','pack-filter-count');search.type='search';search.placeholder='Знайти предмет у сумці';search.setAttribute('aria-label','Пошук в інвентарі');search.value=bagQuery;
for(const [id,name]of Object.entries({all:'Усі предмети',gear:'Спорядження',resource:'Ресурси',tool:'Інструменти',potion:'Зілля',mount:'Скакуни'})){const option=el('option','',name);option.value=id;filter.append(option);}filter.value=bagFilter;filter.setAttribute('aria-label','Категорія предметів');
const applyFilter=()=>{bagQuery=search.value;bagFilter=filter.value;const q=bagQuery.trim().toLocaleLowerCase('uk-UA');let shown=0;for(const node of grid.children){const entry=byKey.get(node.dataset.itemKey),fits=bagFilter==='all'||bagFilter==='gear'&&entry&&['variant','armor','outfit','support','extra'].includes(entry.slot)||entry?.slot===bagFilter;const visible=(!q||entry?.name.toLocaleLowerCase('uk-UA').includes(q))&&fits;node.hidden=!visible;if(visible&&entry)shown++;}count.textContent=shown+' / '+all.length+' предметів · '+R.inventoryLayout(s).filter(Boolean).length+' зайнятих комірок';};search.oninput=applyFilter;filter.onchange=applyFilter;const reset=btn('Скинути',()=>{search.value='';filter.value='all';applyFilter();});toolbar.append(search,filter,reset,count);grid.before(toolbar);applyFilter();
const load=el('progress','pack-load');load.max=R.capacity(s);load.value=R.weight(s);load.setAttribute('aria-label','Вага сумки');bag.querySelector('.pack-balance').after(load);const detail""")
    inventory = replace_once(inventory, "draft={...world.state.appearance};const names", "draft={...world.state.appearance},bagQuery='',bagFilter='all';const names")
    inventory = replace_once(inventory, "detail.append(art,copy);if(['variant'", "copy.append(el('small','pack-item-meta',item.slot==='resource'?'Вага стосу: '+(item.quantity*R.RESOURCES[item.id].weight).toFixed(1):'Тир T'+item.tier+' · '+(Object.values(gear).includes(item.key)?'Екіпіровано':'У колекції')));detail.append(art,copy);if(['variant'")
    inventory = replace_once(inventory, "Object.values(gear).includes(item.key)));if(item.slot==='potion')", "Object.values(gear).includes(item.key)||world.inCombat()||item.slot==='support'&&!R.offhandActive(s)));if(item.slot==='potion')")
    inventory = replace_once(inventory, "else detail.append(el('p','','Обери предмет.'));", "else detail.append(el('p','','Обери предмет, щоб побачити характеристики й доступні дії.'));" )
    inventory = replace_once(inventory,"parts={skin:", "parts={model:'Модель персонажа',skin:")
    inventory = replace_once(inventory,"const grid=el('div','pack-grid');","const grid=el('div','pack-grid');grid.style.setProperty('--cols',R.inventoryLayout(s).length>60?'12':'8');")
    (HERE / 'inventory.js').write_text(inventory)
    html = re.sub(r'src="../homow-inventory\.js[^"]*"', 'src="inventory.js?v='+VERSION+'"', html)
    hud = (ROOT / 'realms-hud.js').read_text()
    hud = replace_once(hud, "const side=document.createElement('nav');side.className='hud-side';side.setAttribute('aria-label','Персонаж і навички');body.append(side);", '')
    hud = replace_once(hud, "else if(['inventoryAction','masteryAction'].includes(id))side.append(b);else nav.append(b);", 'else nav.append(b);')
    hud = replace_once(hud, "if(hotkey){const k=document.createElement('kbd');", "const labelNode=document.createElement('span');labelNode.className='hud-button-label';labelNode.textContent=label;b.append(labelNode);if(hotkey){const k=document.createElement('kbd');")
    hud = replace_once(hud, "settings.append(fullscreen);add('hudSettings','settings','Налаштування',()=>open(settings));", """settings.append(fullscreen);add('hudSettings','settings','Налаштування',()=>open(settings));
const coins=document.querySelector('.world-coins');if(coins){coins.remove();body.append(coins);}
const HUD_BLOCKS=['.world-hud','.world-coins','.hud-menu','.hud-minimap','.world-actions','.hud-utility'],HUD_SELECTOR=HUD_BLOCKS.join(','),HUD_SCALES=[75,80,85,90,95,100,105,110,115,120,125,130,135,140,145,150];
const layoutPrefs=(()=>{try{const s=JSON.parse(localStorage.getItem('homow_beta_hud_v1'));return {scale:HUD_SCALES.includes(s?.scale)?s.scale:100,pos:Object.fromEntries(Object.entries(s?.pos||{}).filter(([key,p])=>HUD_BLOCKS.includes(key)&&Number.isFinite(p?.x)&&Number.isFinite(p?.y)))};}catch{return {scale:100,pos:{}};}})();
const layoutSave=()=>{try{localStorage.setItem('homow_beta_hud_v1',JSON.stringify(layoutPrefs));}catch{}};
const hudTop=()=>Math.max(8,(document.querySelector('.beta-banner')?.getBoundingClientRect().bottom||0)+8);
const hudZoom=el=>Math.max(.5,Number.parseFloat(getComputedStyle(el).zoom)||1);
const hudFit=(el,x,y,snap=0)=>{const r=el.getBoundingClientRect(),top=hudTop(),maxX=Math.max(8,innerWidth-r.width-8),maxY=Math.max(top,innerHeight-r.height-8);let nx=Math.round(Math.max(8,Math.min(maxX,x))),ny=Math.round(Math.max(top,Math.min(maxY,y)));if(snap){if(x<=8+snap)nx=8;else if(x>=maxX-snap)nx=maxX;if(y<=top+snap)ny=top;else if(y>=maxY-snap)ny=maxY;}return {x:nx,y:ny};};
const hudPlace=(el,x,y,snap=false)=>{const zoom=hudZoom(el),p=hudFit(el,x,y,snap?14:0);el.classList.add('hud-free');el.style.left=p.x+'px';el.style.top=p.y+'px';for(let i=0;i<2;i++){const r=el.getBoundingClientRect();el.style.left=(Number.parseFloat(el.style.left)+(p.x-r.left)/zoom)+'px';el.style.top=(Number.parseFloat(el.style.top)+(p.y-r.top)/zoom)+'px';}return p;};
const layoutApply=()=>{document.documentElement.style.setProperty('--hud-scale',layoutPrefs.scale/100);for(const key of HUD_BLOCKS){const el=document.querySelector(key);if(!el)continue;const p=layoutPrefs.pos[key];if(p)hudPlace(el,p.x,p.y);else{el.classList.remove('hud-free');el.style.left='';el.style.top='';}}};
const layoutEditing=()=>document.documentElement.hasAttribute('data-hud-editing');
document.addEventListener('pointerdown',e=>{if(!layoutEditing())return;const el=e.target.closest(HUD_SELECTOR);if(!el)return;e.preventDefault();e.stopPropagation();const key=HUD_BLOCKS.find(b=>el.matches(b)),r=el.getBoundingClientRect(),start={x:e.clientX,y:e.clientY,left:r.left,top:r.top};const move=ev=>{layoutPrefs.pos[key]=hudPlace(el,start.left+ev.clientX-start.x,start.top+ev.clientY-start.y,true);};const up=()=>{removeEventListener('pointermove',move);removeEventListener('pointerup',up);removeEventListener('pointercancel',up);layoutSave();};addEventListener('pointermove',move);addEventListener('pointerup',up);addEventListener('pointercancel',up);},true);
document.addEventListener('click',e=>{if(layoutEditing()&&e.target.closest(HUD_SELECTOR)){e.preventDefault();e.stopPropagation();}},true);
addEventListener('resize',layoutApply);
layoutApply();
const layoutBox=document.createElement('fieldset');layoutBox.className='hud-layout-box';const legend=document.createElement('legend');legend.textContent='Розмір і розташування інтерфейсу';const scaleLabel=document.createElement('label');scaleLabel.textContent='Розмір інтерфейсу';const scaleSel=document.createElement('select');scaleSel.id='hudScale';for(const v of HUD_SCALES){const o=document.createElement('option');o.value=String(v);o.textContent=v+'%';scaleSel.append(o);}scaleSel.value=String(layoutPrefs.scale);scaleLabel.append(scaleSel);const moveBtn=document.createElement('button');moveBtn.id='hudMoveMode';moveBtn.type='button';moveBtn.textContent='Перемістити блоки';moveBtn.setAttribute('aria-pressed','false');const resetBtn=document.createElement('button');resetBtn.id='hudLayoutReset';resetBtn.type='button';resetBtn.textContent='Скинути розташування';const hint=document.createElement('small');hint.className='hud-layout-hint';hint.textContent='Увімкніть і перетягніть блоки: вони прилигають до країв екрана.';const setEditing=on=>{if(on)document.documentElement.setAttribute('data-hud-editing','');else document.documentElement.removeAttribute('data-hud-editing');moveBtn.setAttribute('aria-pressed',String(on));moveBtn.textContent=on?'Завершити переміщення':'Перемістити блоки';};moveBtn.addEventListener('click',()=>{const on=!layoutEditing();setEditing(on);if(on)settings.close();});resetBtn.addEventListener('click',()=>{layoutPrefs.pos={};layoutSave();layoutApply();});scaleSel.addEventListener('change',()=>{layoutPrefs.scale=Number(scaleSel.value);layoutSave();layoutApply();});document.addEventListener('keydown',e=>{if(e.key==='Escape'&&layoutEditing())setEditing(false);},true);layoutBox.append(legend,scaleLabel,moveBtn,resetBtn,hint);settings.append(layoutBox);""")
    (HERE / 'hud.js').write_text(hud)
    html = re.sub(r'src="../realms-hud\.js[^"]*"', 'src="hud.js?v='+VERSION+'"', html)
    market = (ROOT / 'homow-market.js').read_text()
    market = replace_once(market, "selected='copper'", 'selected=null')
    market = replace_once(market, "const header=make('div','exchange-row exchange-head');", "const groupOf=(id,r)=>r.family?r.family+(id.endsWith('_refined')?'_refined':''):id,groups=new Map();for(const entry of filtered){const key=groupOf(...entry);if(!groups.has(key))groups.set(key,[]);groups.get(key).push(entry);}if(!filtered.some(([id])=>id===selected))selected=null;const header=make('div','exchange-row exchange-head');")
    start = market.index('for(const [id,r] of filtered){')
    end = market.index('if(!filtered.length)list.append', start)
    market = market[:start]+'''for(const [key,entries]of groups){const [id,r]=entries[0],b=button('',()=>{selected=id;api.refresh();});b.className='exchange-row'+(entries.some(([kind])=>kind===selected)?' selected':'');b.dataset.marketItem=id;b.dataset.marketGroup=key;
const name=make('span','exchange-item'),icon=make('i');icon.innerHTML=A.icon(r.family==='ore'?'iron':r.family||id,r.tier||0);name.append(icon,make('strong','',r.name.split(' · ')[0]));
const prices=entries.map(([kind])=>mode==='buy'?Math.ceil(world.quote(kind)*1.3):world.quote(kind)),low=Math.min(...prices),high=Math.max(...prices);
b.append(name,make('span','tier-tag',String(entries.length)),make('span','',String(entries.reduce((n,[kind])=>n+s.bank[kind]+s.resources[kind],0))),make('b','',low===high?String(low):low+'–'+high));list.append(b);}'''+market[end:]
    market = replace_once(market, "['ПРЕДМЕТ','ТИР','У ТЕБЕ','ЦІНА / ШТ.']", "['ТИП ПРЕДМЕТА','ВАР.','У ТЕБЕ','ЦІНА / ШТ.']")
    market = replace_once(market, 'const r=R.RESOURCES[selected];if(!r)return;', '''if(selected===null){detail.append(make('p','','Обери тип предмета, щоб розгорнути тири, характеристики й торгівлю.'));return;}
const r=R.RESOURCES[selected],entries=groups.get(groupOf(selected,r));if(entries.length>1){const label=make('label','stock-select','Тир ресурсу'),select=make('select');select.setAttribute('aria-label','Тир ресурсу');for(const [id,item]of entries){const option=make('option','',item.name);option.value=id;select.append(option);}select.value=selected;select.onchange=()=>{selected=select.value;api.refresh();};label.append(select);detail.append(label);}''')
    market = replace_once(market, "const amount=make('input');", "const presets=make('div','exchange-presets');for(const n of [1,5,10,100])presets.append(button(String(n),()=>{amount.value=n;update();}));presets.append(button('MAX',()=>{const price=mode==='buy'?Math.ceil(world.quote(selected)*1.3):world.quote(selected);amount.value=Math.max(1,Math.min(1000,mode==='buy'?Math.floor(s.silver/price):Math.max(s.resources[selected],s.bank[selected])));update();}));detail.append(presets);const amount=make('input');")
    market = replace_once(market, "const b=button('Продати '+name.toLowerCase(),", "const b=button('Продати '+name.toLowerCase()+' · '+qty+' → ◈ '+(valid?qty*price:0),")
    market = replace_once(market, "'Купити → у сховище',", "'Купити '+qty+' → у сховище',")
    (HERE / 'market.js').write_text(market)
    html = re.sub(r'src="../homow-market\.js[^"]*"', 'src="market.js?v='+VERSION+'"', html)
    html = html.replace('</head>', '<link rel="stylesheet" href="inventory.css?v='+VERSION+'"></head>')
    html = html.replace('</head>', '<link rel="stylesheet" href="destiny.css?v='+VERSION+'"></head>')
    html = html.replace('</head>', '<link rel="stylesheet" href="world.css?v='+VERSION+'"></head>')
    html = replace_once(html, '<canvas id="worldMap"', '<p id="encounterStatus" class="encounter-status" role="timer"></p><canvas id="worldMap"')
    html = html.replace('<body>', '<body><aside class="beta-banner">3D-бета '+VERSION+' · Повний світ · Локальна перевірка <a href="../">Основна гра</a></aside>')
    html = re.sub(r'(<script src="core\.js[^"]*"></script>)', r'\1<script src="layout.js?v='+VERSION+'"></script>', html)
    html = html.replace('<script src="client.js', '<script src="camera3d.js?v='+VERSION+'"></script><script src="materials.js?v='+VERSION+'"></script><script src="raster.js?v='+VERSION+'"></script><script src="faceted-meshes.js?v='+VERSION+'"></script><script src="world-scale.js?v='+VERSION+'"></script><script src="tree-art.js?v='+VERSION+'"></script><script src="body-pick.js?v='+VERSION+'"></script><script src="armory.js?v='+VERSION+'"></script><script src="armory-icons.js?v='+VERSION+'"></script><script src="avatar.js?v='+VERSION+'"></script><script src="scene3d.js?v='+VERSION+'"></script><script src="encounter-sites.js?v='+VERSION+'"></script><script src="world.js?v='+VERSION+'"></script><script src="skills.js?v='+VERSION+'"></script><script src="world-style.js?v='+VERSION+'"></script><script src="world-art.js?v='+VERSION+'"></script><script src="creature-art.js?v='+VERSION+'"></script><script src="motion.js?v='+VERSION+'"></script><script src="mount-art.js?v='+VERSION+'"></script><script src="world-scene.js?v='+VERSION+'"></script><script src="portrait.js?v='+VERSION+'"></script><script src="tools.js?v='+VERSION+'"></script><script src="client.js')
    html = html.replace('Hold Monsters World · HoMoW', 'HoMoW · Повний світ · 3D-бета '+VERSION)
    html = html.replace('пробіл — атака', 'ЛКМ — атака')
    (HERE / 'index.html').write_text(html.rstrip()+'\n')
    ui = (ROOT / 'realms-ui.js').read_text()
    ui = replace_once(ui, "$('heroLevel').textContent=", "$('betaXpReadout').textContent=s.level===650?'XP · максимум':s.level===100&&!s.monolithAwakened?'Резерв: '+s.reserveXp+' XP':s.xp+' / '+R.xpGoal(s)+' XP';$('heroLevel').textContent=")
    ui = replace_once(ui, "s.xp+' / '+R.xpGoal(s)+' XP';$('heroSilver')", "$('betaXpReadout').textContent+(s.level===100&&!s.monolithAwakened?' · пробуди моноліт за перевалом':'');$('heroSilver')")
    ui = ui.replace("notice('Ти повернувся до табору. Ресурси збережено.');", "notice('Повернення: '+world.homeName()+'. Ресурси збережено.');").replace("announce('Повернення до табору')", "announce('Відродження · '+world.homeName())")
    ui = replace_once(ui, "if(expeditions.interact())return;", "const local=Object.entries(R.townTraders(world.state)).filter(([id])=>R.nearby(world.state,id)).sort((a,b)=>Math.hypot(a[1].x-world.state.x,a[1].y-world.state.y)-Math.hypot(b[1].x-world.state.x,b[1].y-world.state.y))[0];if(local&&Math.hypot(local[1].x-world.state.x,local[1].y-world.state.y)<60){panels.town(local[0]);return;}if(expeditions.interact())return;")
    ui = replace_once(ui, "if(expeditions.targetAt(p))return;", "if(world.nearCamp()&&scene.camera){const rect=canvas.getBoundingClientRect(),px=event.clientX-rect.left,py=event.clientY-rect.top;const hit=Object.entries(R.townTraders(world.state)).find(([,n])=>{const foot=scene.project(n.x,n.y,0),head=scene.project(n.x,n.y,65),width=Math.max(10,(foot.y-head.y)*.32);return Math.abs(px-foot.x)<=width&&py>=head.y&&py<=foot.y+4;});if(hit){panels.town(hit[0]);return;}}if(expeditions.targetAt(p))return;")
    ui = replace_once(ui, "+${event.xp} досвіду", "+${event.xp} ${world.state.level===100&&!world.state.monolithAwakened?'XP у резерв':'XP'}")
    ui = replace_once(ui, "hint.textContent=closest?", "const landmark=['inn','hall'].map(id=>R.CITY_LANDMARKS[id]).find(n=>Math.hypot(s.x-n.x,s.y-n.y)<105);hint.textContent=landmark&&(!closest||Math.hypot(closest[1].x-s.x,closest[1].y-s.y)>=60)?'E · '+landmark.name:closest?")
    ui = replace_once(ui, 'M.decorate(A,R);', 'M.decorate(A,R);window.HoMoWArmoryIcons.install(A,R);')
    ui = replace_once(ui, "$('abilityAction').title='R · '+ability.name+' · '+ability.description;", "$('abilityAction').title='R · '+ability.name+' · '+ability.description;$('abilityAction').querySelector('small').firstChild.textContent=ability.name+' ';$('abilityAction').setAttribute('aria-label',ability.name);" )
    ui = replace_once(ui, "document.querySelector('.world-actions').append(mountAction);", "document.querySelector('.hud-utility').append(mountAction);" )
    ui = replace_once(ui, "let activityAt=0;", "for(const button of document.querySelectorAll('.hud-round')){if(button.id==='pvpMenu'){button.replaceChildren();button.insertAdjacentHTML('afterbegin',A.icon('sword'));}if(button.querySelector('.hud-button-label'))continue;const text=document.createElement('span');text.className='hud-button-label';text.textContent=button.getAttribute('aria-label')||button.title;button.append(text);}let activityAt=0;" )
    ui = replace_once(ui, "function notice(text){$('worldNotice').textContent=text;}", "function notice(text){if(/торговий день|котирування ресурсів/i.test(text))return;$('worldNotice').textContent=text;}")
    ui = replace_once(ui, "$('worldSaveState').textContent='Прогрес збережено · v'+window.BrukRelease.version;return true;", "return true;")
    ui = replace_once(ui, "catch{$('worldSaveState').textContent='Браузер не зберіг прогрес';return false;}", "catch{notice('Браузер не зберіг прогрес.');return false;}")
    ui = replace_once(ui, "KEY='brukivka_realms_v1'", "KEY='homow_beta_full_v1'")
    ui = ui.replace("const raw=localStorage.getItem(KEY);", "const raw=localStorage.getItem(KEY)||localStorage.getItem('brukivka_realms_v1');")
    ui = ui.replace("if(raw&&saved.schema!==2&&!localStorage.getItem('brukivka_realms_backup_v1'))localStorage.setItem('brukivka_realms_backup_v1',raw);", '')
    ui = replace_once(ui, 'const world=new R.World(saved);', 'const world=new window.HoMoWFull.World(saved);')
    ui = replace_once(ui, "  function screenToWorld(event){"+ui.split('  function screenToWorld(event){')[1].split('\n')[0], '  function screenToWorld(event){const r=canvas.getBoundingClientRect();return window.HoMoWBodyPick.pick(scene,event.clientX-r.left,event.clientY-r.top);}')
    start = ui.index('  function draw(dt){')
    end = ui.index('  function minimap()', start)
    ui = ui[:start] + '''  const scene=new window.HoMoWFull.Scene(canvas);
  window.HoMoWBetaRuntime={world,scene,save:()=>save()};
  let loadingImportedSave=false;
  window.HoMoWBetaTools.mount(world,scene,()=>keys.clear(),raw=>{
    const normalized=new window.HoMoWFull.World(raw).save();
    localStorage.setItem(KEY,JSON.stringify(normalized));
    loadingImportedSave=true;
    window.location.reload();
  });
  let pointer=null,drag=null;
  canvas.addEventListener('pointermove',e=>{pointer=e;if(drag){scene.rotate((e.clientX-drag)*.008);drag=e.clientX;}if(scene.camera)world.aimTarget=screenToWorld(e);});
  canvas.addEventListener('pointerleave',()=>{pointer=null;world.aimTarget=null;drag=null;});
  canvas.addEventListener('contextmenu',e=>e.preventDefault());
  canvas.addEventListener('pointerdown',e=>{if(e.button===2){drag=e.clientX;canvas.setPointerCapture(e.pointerId);}});
  canvas.addEventListener('pointerup',()=>drag=null);
  canvas.addEventListener('wheel',e=>{e.preventDefault();scene.magnify(e.deltaY>0?.94:1.06);},{passive:false});
  function draw(dt){
    scene.render(world,effects);camera.x=scene.cx-viewWidth/2;camera.y=scene.cz-viewHeight/2;
    if(pointer)world.aimTarget=screenToWorld(pointer);
    window.BrukRealmsMetrics.visible=scene.visible;
    for(let i=effects.length-1;i>=0;i--){effects[i].life-=dt;if(effects[i].life<=0)effects.splice(i,1);}
  }
''' + ui[end:]
    ui = replace_once(ui, "if(target)world.selectMonster(target.id);", "if(target){world.aimTarget=p;world.attack();}")
    ui = ui.replace("else notice('Рух — WASD або стрілки. E — взаємодія поруч.');", "else{world.aimTarget=p;world.attack();}")
    # Aim on every left click, after non-combat interaction checks.
    ui = ui.replace("const target=world.monsters.filter", "world.aimTarget=p;const target=world.monsters.filter")
    ui = replace_once(ui, "world.monsters.filter(m=>m.alive&&Math.hypot(m.x-p.x", "world.monsters.filter(m=>m.alive&&scene.canSee(m,0,true)&&Math.hypot(m.x-p.x")
    ui = replace_once(ui, "node=world.nodes.find(n=>Math.hypot(n.x-p.x", "node=world.nodes.find(n=>scene.canSee(n,0,true)&&Math.hypot(n.x-p.x")
    # Apply camera-relative axes to the existing simulation (all collisions unchanged).
    ui = replace_once(ui, 'world.update(step,{x,y,attack:', 'world.update(step,{...window.HoMoWCamera3D.movement(x,y,scene.yaw),attack:')
    ui = replace_once(ui, "attack:keys.has('Space')", 'attack:false')
    ui = replace_once(ui, "'Space',", '')
    ui = ui.replace("const running=!(profile.open()", "const running=!(document.querySelector('dialog[open]')||profile.open()")
    ui = replace_once(ui, 'function save(){', 'function save(){if(loadingImportedSave)return true;')
    ui = replace_once(ui, 'if(running){const x=', 'if(!running||!dt)world.syncEncounter();if(running){const x=')
    ui = ui.replace("window.BrukRelease.version", "(window.BrukRelease.version+' · бета')")
    ui = ui.replace("})();", "document.querySelectorAll('#gameLocale option:not([value=uk])').forEach(el=>el.remove());document.documentElement.lang='uk';document.querySelector('.homow-download')?.setAttribute('href','../homow.html');})();")
    (HERE / 'client.js').write_text('// Generated by beta/build.py; edit canonical UI or this generator.\n'+ui.rstrip()+'\n')

if __name__ == '__main__': build()
