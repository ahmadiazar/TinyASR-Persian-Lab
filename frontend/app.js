const $ = s => document.querySelector(s)
const rec=$('#record'), go=$('#go'), pick=$('#pick'), file=$('#file'), player=$('audio'), out=$('textarea')
const statusLine=$('[role=status]'), ctx=$('canvas').getContext('2d')
let en=false, busy=false, recording=false, blob, recorder, url, result, timer, message=['',''], version=0
const t=(fa,eng)=>en?eng:fa
const say=(...pair)=>{message=pair;statusLine.textContent=t(...pair)}
function draw(values=[]){
  ctx.clearRect(0,0,1200,170)
  ctx.fillStyle='#76ebc0'
  for(let i=0;i<150;i++){
    const v=values[Math.floor(i*values.length/150)]||0
    const h=Math.min(165,5+Math.sqrt(v)*150)
    ctx.fillRect(i*8,85-h/2,4,h)
  }
}
function render(){
  document.documentElement.dir=en?'ltr':'rtl'
  document.documentElement.lang=en?'en':'fa'
  $('#lang').textContent=t('English','فارسی')
  document.querySelectorAll('[data-en]').forEach(el=>{
    el.dataset.fa??=el.textContent
    el.textContent=t(el.dataset.fa,el.dataset.en)
  })
  rec.textContent=recording?t('■ پایان ضبط','■ Stop'):t('● ضبط صدا','● Record')
  pick.disabled=$('#reset').disabled=busy||recording
  rec.disabled=busy
  go.disabled=busy||recording||!blob
  say(...message)
  const stats=$('#stats')
  stats.replaceChildren()
  for(const [key,label,unit] of [['seconds',t('مدت صوت','Audio'),' s'],['inference',t('تشخیص','Inference'),' s'],['total',t('زمان کل','Total'),' s'],['rtf','RTF',''],['cpu','CPU','%'],['rss_mib','RSS',' MiB']]){
    const box=document.createElement('div'), val=document.createElement('b')
    box.textContent=label
    val.textContent=result?Number(result[key].toFixed(3))+unit:'—'
    box.append(val);stats.append(box)
  }
}
function choose(data){
  const id=++version
  if(url)URL.revokeObjectURL(url)
  player.pause();player.removeAttribute('src');player.load();player.hidden=true
  blob=result=null;out.value=$('#name').textContent='';draw();say('','')
  if(data?.size>256*1024**2)say('حجم فایل بیش از حد مجاز است.','File is too large.')
  else if(data?.size){
    blob=data;player.src=url=URL.createObjectURL(data);player.hidden=false
    $('#name').textContent=data.name||t('ضبط میکروفون','Microphone')
    if(data.size<=12*1024**2)preview(data,id).catch(()=>{})
    else say('نمودار موج پس از پردازش نمایش داده می‌شود.','Waveform available after transcription.')
  }
  render()
}
async function preview(data,id){
  const ac=new AudioContext({sampleRate:16000})
  try{
    const buffer=await ac.decodeAudioData(await data.arrayBuffer())
    if(id!==version||result)return
    const samples=buffer.getChannelData(0), peaks=new Float32Array(150)
    for(let i=0;i<samples.length;i+=5){
      let k=Math.floor(i*150/samples.length)
      peaks[k]=Math.max(peaks[k],Math.abs(samples[i]))
    }
    draw(peaks)
  }finally{await ac.close()}
}
$('#lang').onclick=()=>{en=!en;render()}
pick.onclick=()=>file.click()
file.onchange=()=>{if(file.files.length)choose(file.files[0]);file.value=''}
$('#reset').onclick=()=>choose(null)
rec.onclick=async()=>{
  if(recording){if(recorder.state==='recording')recorder.stop();return}
  let stream
  busy=true;render()
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:true})
    recorder=new MediaRecorder(stream)
    const parts=[]
    let size=0
    recorder.ondataavailable=e=>{
      parts.push(e.data);size+=e.data.size
      if(size>=250*1024**2&&recorder.state==='recording')recorder.stop()
    }
    recorder.onstop=()=>{
      clearInterval(timer);stream.getTracks().forEach(track=>track.stop())
      recording=false;choose(new Blob(parts,{type:recorder.mimeType}))
    }
    player.pause();recorder.start(1000);recording=true
    let seconds=0
    say('در حال ضبط…','Recording…')
    timer=setInterval(()=>{
      seconds++;say('ضبط · '+seconds+' ثانیه','Recording · '+seconds+' s')
    },1000)
  }catch{
    stream?.getTracks().forEach(track=>track.stop())
    say('دسترسی میکروفون را بررسی کن.','Check microphone permission.')
  }finally{busy=false;render()}
}
go.onclick=async()=>{
  busy=true;result=null;out.value='';say('در حال پردازش…','Processing…');render()
  try{
    const res=await fetch('/transcribe',{method:'POST',headers:{'X-Lab':'1'},body:blob})
    if(!res.ok){
      if(res.status===413)return say('حداکثر حجم فایل ۲۵۶ مگابایت است.','Limit 256 MiB')
      if(res.status===429)return say('سرویس مشغول است.','Service busy.')
      throw Error()
    }
    result=await res.json();out.value=result.text;draw(result.peaks)
    if(result.text)say('متن آماده است.','Transcript ready.')
    else say('گفتاری تشخیص داده نشد.','No speech detected.')
  }catch{say('فایل صوتی یا اتصال به سرویس را بررسی کن.','Check the audio and local service.')}
  finally{busy=false;render()}
}
$('#copy').onclick=async()=>{
  try{await navigator.clipboard.writeText(out.value);say('کپی شد.','Copied.')}
  catch{out.select();say('Ctrl+C را بزن.','Press Ctrl+C.')}
}
$('#save').onclick=()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([out.value],{type:'text/plain;charset=utf-8'}))
  a.download='transcript.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
choose(null)
