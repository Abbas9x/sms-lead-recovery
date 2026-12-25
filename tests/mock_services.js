// Stand-in for Google Sheets, Twilio, Claude and SMTP. Records everything.
const http=require('http'),net=require('net');
const H={leads:['id','timestamp','name','phone','message_body','service_requested','urgency','intent_score','recommended_action','summary','follow_up_question','status','notes','last_contact','injection_flagged','booking_link_sent'],opt_outs:['phone','opted_out_at','businessId'],error_log:['timestamp','phone','error_type','error_message','raw_input','node_name'],rate_limit_log:['phone','last_seen','request_count']};
let S,sms,claude,mail,fail;const reset=()=>{S={};for(const k in H)S[k]=[[...H[k]]];sms=[];claude=[];mail=[];fail={}};reset();
const names=Object.keys(H);
const col=c=>[...c].reduce((a,x)=>a*26+x.charCodeAt(0)-64,0)-1;
const conv=(v,m)=>m==='USER_ENTERED'&&typeof v==='string'&&/^\+?\d+$/.test(v)?Number(v):v; // what Google does with +1713...
function rng(r){let[n,c='']=r.split('!');n=n.replace(/'/g,'');const m=/^([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?$/.exec(c)||[];return{n,c1:m[1]?col(m[1]):0,r1:m[2]?+m[2]:1,c2:m[3]?col(m[3]):(m[1]&&!c.includes(':')?col(m[1]):99),r2:m[4]?+m[4]:(c.includes(':')||!c?1e6:+m[2]||1e6)}}
function put(r,vals,mode){const g=rng(r);vals.forEach((row,i)=>{const R=g.r1-1+i;while(S[g.n].length<=R)S[g.n].push([]);row.forEach((v,j)=>{if(v===null||v===undefined)return;const t=S[g.n][R];while(t.length<=g.c1+j)t.push('');t[g.c1+j]=conv(v,mode)})})}
http.createServer((q,s)=>{let b='';q.on('data',d=>b+=d);q.on('end',()=>{const u=new URL(q.url,'http://x'),p=decodeURIComponent(u.pathname);const J=(o,c=200)=>{s.writeHead(c,{'content-type':'application/json'});s.end(JSON.stringify(o))};
 if(p==='/state')return J({S,sms,claude,mail});
 if(p==='/reset'){reset();return J({})}
 if(p==='/fail'){fail=JSON.parse(b);return J({})}
 if(p==='/seed'){const d=JSON.parse(b);for(const k in d)for(const o of d[k])S[k].push(H[k].map(h=>o[h]??''));return J({})}
 if(p.includes('/Messages.json')){const f=Object.fromEntries(new URLSearchParams(b));if(fail.sms&&fail.sms===f.To)return J({code:30000,message:'fail'},400);if(!f.To||f.To==='undefined')return sms.push({...f,REJECTED:true}),J({code:21211,message:"Invalid 'To'"},400);sms.push(f);return J({sid:'SM'+sms.length,status:'queued',to:f.To,body:f.Body},201)}
 if(p.startsWith('/v1/messages')){const m=JSON.parse(b);claude.push(m);if(fail.claude==='500')return J({error:'x'},500);const t=m.messages[0].content.split('\n\nAnalyze')[0];let o={name:null,service_requested:'AC repair',urgency:'medium',intent_score:65,summary:'s',recommended_action:'followup',follow_up_question:'Which day works?'};
  if(/today|asap/i.test(t))o={...o,name:'Sam Lee',urgency:'high',intent_score:92,recommended_action:'book'};if(/just looking/i.test(t))o={...o,intent_score:30,recommended_action:'followup'};if(/spam/i.test(t))o={...o,intent_score:0,recommended_action:'ignore'};
  let txt=JSON.stringify(o);if(/fence/i.test(t))txt='```json\n'+txt+'\n```';if(/garble/i.test(t))txt='sorry no';return J({content:[{type:'text',text:txt}]})}
 let m;if(fail.sheets&&p.includes(fail.sheets)&&q.method==='GET'&&p.includes('/values/'))return J({error:{code:503,message:'down'}},503);
 if(m=/\/values:batchUpdate$/.exec(p)){const d=JSON.parse(b);d.data.forEach(x=>put(x.range,x.values,d.valueInputOption));return J({})}
 if(m=/\/v4\/spreadsheets\/[^/]+\/values\/(.+?)(:append)?$/.exec(p)){if(q.method==='GET'){const g=rng(m[1]);let r=S[g.n].slice(g.r1-1,g.r2).map(x=>x.slice(g.c1,g.c2+1));while(r.length&&!r[r.length-1].length)r.pop();return J(r.length?{values:r}:{})}
  const d=JSON.parse(b),g=rng(m[1]),mode=u.searchParams.get('valueInputOption');put(m[2]?g.n+'!A'+(S[g.n].length+1):g.n+'!A'+g.r1,d.values,mode);return J({})}
 if(/:batchUpdate$/.test(p)){for(const r of JSON.parse(b).requests)if(r.deleteDimension){const x=r.deleteDimension.range;S[names[x.sheetId]].splice(x.startIndex,x.endIndex-x.startIndex)}return J({})}
 if(/\/v4\/spreadsheets\/[^/]+$/.test(p))return J({sheets:names.map((n,i)=>({properties:{sheetId:i,title:n,gridProperties:{rowCount:1000,columnCount:26}}}))});
 J({unknown:p},404)})}).listen(9911);
net.createServer(c=>{let data=false,buf='';c.write('220 x\r\n');c.on('error',()=>{});c.on('data',d=>{const t=d.toString();if(data){buf+=t;if(buf.includes('\r\n.\r\n')){mail.push(buf);buf='';data=false;c.write('250 ok\r\n')}return}
 for(const l of t.split('\r\n').filter(Boolean)){if(/^EHLO|^HELO/i.test(l))c.write('250 x\r\n');else if(/^DATA/i.test(l)){data=true;c.write('354 go\r\n')}else if(/^QUIT/i.test(l)){c.write('221 bye\r\n');c.end()}else c.write('250 ok\r\n')}})}).listen(9925);
