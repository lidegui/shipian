import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { invoke } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import { open } from '@tauri-apps/plugin-dialog';
import './style.css';

type Quality = {id:string;label:string;codec:string;size?:number};
type Video = {id:string;platform:string;title:string;author:string;duration?:number;qualities:Quality[];recommended:string;subtitles:{id:string;label:string}[]};
type Download = {file:string;subtitleFile?:string;size:number;title:string;quality:string};
type Event = {jobId:string;type:string;stage?:string;percent?:number|null;speed?:number;eta?:number;message?:string;operation?:string;data?:Video|Download};
const platforms:Record<string,string> = {bilibili:'B站',douyin:'抖音',xiaohongshu:'小红书'};
const bytes=(n?:number)=> !n ? '' : n>=1024**3?`${(n/1024**3).toFixed(1)} GB`:n>=1024**2?`${(n/1024**2).toFixed(1)} MB`:`${Math.round(n/1024)} KB`;
const duration=(n?:number)=>n?`${Math.floor(n/60)}:${String(Math.floor(n%60)).padStart(2,'0')}`:'';
function Icon({name,size=20}:{name:string;size?:number}) {
 const paths:Record<string,React.ReactNode> = {
  download:<><path d="M12 3v12m-5-5 5 5 5-5"/><path d="M4 15v5h16v-5"/></>,
  folder:<path d="M3 6h6l2 2h10v12H3zM3 6V4h6l2 2h8v2"/>,
  arrow:<path d="m9 5 7 7-7 7"/>,
  check:<path d="m5 12 4 4L19 6"/>,
  close:<path d="m6 6 12 12M6 18 18 6"/>,
  link:<><path d="m10 14 4-4"/><path d="M8 16 6 18a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m4-4 2-2a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0" transform="translate(1 0) scale(.9)"/></>,
  video:<><rect x="3" y="5" width="18" height="14" rx="3"/><path d="m10 9 5 3-5 3z"/></>,
  caption:<><rect x="2" y="5" width="20" height="14" rx="3"/><path d="M10 10H7v4h3m7-4h-3v4h3"/></>,
 };
 return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]||paths.video}</svg>;
}
function App(){
 const [text,setText]=useState('');const [source,setSource]=useState('');
 const [video,setVideo]=useState<Video|null>(null);const [quality,setQuality]=useState('');const [subtitle,setSubtitle]=useState('');
 const [directory,setDirectory]=useState(()=>localStorage.getItem('shipian-directory')||'');
 const [busy,setBusy]=useState(false);const [operation,setOperation]=useState('');const [stage,setStage]=useState('');
 const [progress,setProgress]=useState<number|null>(null);const [speed,setSpeed]=useState(0);const [error,setError]=useState('');
 const [history,setHistory]=useState<Download[]>([]);const [ready,setReady]=useState(false);const [cancelling,setCancelling]=useState(false);
 const active=useRef('');const pendingSource=useRef('');
 useEffect(()=>{
  let disposed=false;let off:(()=>void)|undefined;
  listen<Event>('download-event',({payload:e})=>{
   if(e.jobId!==active.current)return;
   if(e.type==='progress'){setStage(e.stage||'处理中');setProgress(e.percent??null);setSpeed(e.speed||0);}
   if(e.type==='error')setError(e.message||'操作失败，请重试。');
   if(e.type==='cancelled'){setStage('已取消');}
   if(e.type==='result'){
    if(e.operation==='inspect'){
     const v=e.data as Video;setVideo(v);setQuality(v.recommended);setSubtitle('');setSource(pendingSource.current);
    }else{
     setHistory(h=>[e.data as Download,...h].slice(0,8));setStage('下载完成');
    }
   }
   if(e.type==='idle'){setBusy(false);setCancelling(false);active.current='';}
  }).then(fn=>{if(disposed)fn();else{off=fn;setReady(true);}}).catch(()=>setError('请在桌面应用中打开下载器。'));
  if(!directory)invoke<string>('default_directory').then(d=>{if(!disposed)setDirectory(d)}).catch(()=>{});
  return()=>{disposed=true;off?.();};
 },[]);
 async function start(op:string){
  if(busy||!ready)return;
  setError('');setBusy(true);setOperation(op);setCancelling(false);setSpeed(0);setProgress(null);
  setStage(op==='inspect'?'读取视频信息':'刷新下载地址');
  if(op==='inspect'){setVideo(null);pendingSource.current=text.trim();}
  const id=crypto.randomUUID();active.current=id;
  try{await invoke('start_job',{id,request:{op,url:op==='inspect'?text.trim():source,quality,subtitle:subtitle||null,directory}});}
  catch(e){setError(String(e));setBusy(false);active.current='';}
 }
 async function cancel(){setCancelling(true);try{await invoke('cancel_job',{id:active.current});}catch(e){setError(String(e));setCancelling(false);}}
 async function chooseDirectory(){try{const d=await open({directory:true,multiple:false,defaultPath:directory||undefined});if(typeof d==='string'){setDirectory(d);localStorage.setItem('shipian-directory',d);}}catch(e){setError(String(e));}}
 async function reveal(path:string){try{await invoke('show_file',{path});}catch(e){setError(String(e));}}
 const changed=!!video&&text.trim()!==source;
 return <div className="app">
  <header><div className="brand"><span className="brand-mark"><Icon name="download" size={22}/></span><strong>拾片</strong><span className="brand-sub">视频下载</span></div><span className="version">轻轻一贴，存下好内容</span></header>
  <main>
   <section className="intro"><h1>喜欢的内容，留在本地。</h1><p>支持 B站、抖音、小红书。粘贴链接或整段分享文字即可。</p></section>
   <section className="input-card" aria-label="视频链接">
    <label htmlFor="share"><Icon name="link" size={17}/> 视频分享链接</label>
    <textarea id="share" value={text} disabled={busy} onChange={e=>setText(e.target.value)} placeholder="粘贴链接或整段分享文字，无需手动删减…" onKeyDown={e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter'&&text.trim())start('inspect')}}/>
    <div className="input-footer"><span>⌘ / Ctrl + Enter 解析</span><button className="primary" disabled={!text.trim()||busy||!ready} onClick={()=>start('inspect')}>{busy&&operation==='inspect'?<><i className="spinner"/>正在解析</>:<>解析视频<Icon name="arrow" size={15}/></>}</button></div>
   </section>
   {error&&<div className="error" role="alert"><span>{error}</span><button className="icon-button" aria-label="关闭错误提示" onClick={()=>setError('')}><Icon name="close" size={16}/></button></div>}
   {video&&<section className="result-card" aria-label="下载选项">
    <div className="video-heading"><span className="video-symbol"><Icon name="video" size={23}/></span><div className="video-info"><div className="meta"><span className={'platform '+video.platform}>{platforms[video.platform]}</span><span>{video.author}</span>{video.duration&&<span>{duration(video.duration)}</span>}</div><h2 title={video.title}>{video.title}</h2></div></div>
    <div className="options">
     <label><span><Icon name="video" size={16}/>清晰度</span><select value={quality} disabled={busy} onChange={e=>setQuality(e.target.value)}>{video.qualities.map(q=><option key={q.id} value={q.id}>{q.label}{q.size?` · 约 ${bytes(q.size)}`:''}</option>)}</select></label>
     <label><span><Icon name="caption" size={16}/>字幕</span><select value={subtitle} disabled={busy||!video.subtitles.length} onChange={e=>setSubtitle(e.target.value)}><option value="">{video.subtitles.length?'不下载字幕':'未获取到独立字幕'}</option>{video.subtitles.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label>
    </div>
    {!video.subtitles.length&&<p className="caption-note">当前公开访问未获取到字幕轨道；画面内的字幕无法单独下载。</p>}
    {subtitle&&<p className="caption-note">字幕将以 SRT / VTT 文件保存在视频旁，保留平台原有时间轴。</p>}
    <div className="download-row"><span>原始媒体 · MP4</span><button className="primary" disabled={busy||!directory||changed} onClick={()=>start('download')}><Icon name="download" size={17}/>下载视频{subtitle?'与字幕':''}</button></div>
    {changed&&<p className="caption-note">链接已修改，请先重新解析。</p>}
   </section>}
   {busy&&<section className="progress-card" aria-live="polite"><div><span className="progress-title"><i className="spinner"/>{cancelling?'正在取消并清理临时文件':stage}</span><button className="text-button" onClick={cancel} disabled={cancelling}>{cancelling?'取消中…':'取消'}</button></div><div className={'progress-track '+(progress===null?'indeterminate':'')}><span style={{width:progress===null?'32%':`${progress}%`}}/></div><div className="progress-detail"><span>{speed?bytes(speed)+'/s':'请稍候'}</span><span>{progress!==null?`${Math.floor(progress)}%`:''}</span></div></section>}
   <div className="save-directory"><Icon name="folder" size={18}/><div><span>保存到</span><button title={directory} disabled={busy} onClick={chooseDirectory}>{directory||'选择保存文件夹'}</button></div><button className="text-button" disabled={busy} onClick={chooseDirectory}>更改</button></div>
   {history.length>0&&<section className="history"><h3>本次下载 <span>{history.length}</span></h3>{history.map(h=><div className="history-item" key={h.file}><span className="done-icon"><Icon name="check" size={17}/></span><div><strong title={h.title}>{h.title}</strong><span>{h.quality} · {bytes(h.size)}{h.subtitleFile?' · 含字幕':''}</span></div><button className="icon-button" title="在文件夹中显示" aria-label={'在文件夹中显示 '+h.title} onClick={()=>reveal(h.file)}><Icon name="folder" size={19}/></button></div>)}</section>}
  </main>
  <footer><span><span className="status-dot"/>本地保存 · 不上传视频</span><span>拾片 0.1.1</span></footer>
 </div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
