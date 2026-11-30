/* global document, window */
import { chromium } from '@playwright/test';
import { mkdir, mkdtemp } from 'node:fs/promises';
import path from 'node:path';

const base = path.resolve('../artifacts/phase9');
await mkdir(base, { recursive: true });
const output = await mkdtemp(path.join(base, 'browser-'));
const browser = await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page = await browser.newPage({viewport:{width:1440,height:900}});
const pages=['System Overview','Streaming Monitor','Drift Intelligence','Adaptation Studio','Historical Memory','Model Registry','Explainability','Experiment Laboratory','Audit and Governance'];
try {
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto('http://127.0.0.1:5178/',{waitUntil:'networkidle'});
  await page.getByText('Checksum verified').waitFor();
  for (const [index,name] of pages.entries()) {
    await page.getByRole('button',{name}).click();
    await page.getByRole('heading',{name,exact:true}).waitFor();
    if (index>1) await page.locator('pre').first().waitFor({timeout:10000});
    if(name==='Drift Intelligence') await page.locator('pre').filter({hasText:'stationary-none'}).waitFor();
    if(name==='Adaptation Studio') await page.locator('pre').filter({hasText:'candidate'}).waitFor();
    if(name==='Historical Memory') {
      await page.getByRole('button',{name:'Inspect history'}).click();
      await page.getByText('1 eligible experiences').waitFor();
      await page.locator('pre').filter({hasText:'6754608eb5394e5e886d952af4550f6d'}).waitFor();
    }
    if(name==='Model Registry') await page.locator('pre').filter({hasText:'historical_simulated_active'}).waitFor();
    if(name==='Explainability') await page.getByText('log_odds',{exact:false}).first().waitFor();
    if(name==='Experiment Laboratory') await page.locator('pre').filter({hasText:'7abf4222830c48d0afa8f148c07977cc'}).waitFor();
    if(name==='Audit and Governance') await page.locator('pre').filter({hasText:'lifecycle'}).waitFor();
    await page.screenshot({path:path.join(output,`${String(index+1).padStart(2,'0')}.png`),fullPage:true});
  }
  await page.getByRole('button',{name:'Streaming Monitor'}).click();
  if (await page.getByRole('button',{name:'Start replay'}).isEnabled()) throw new Error('Replay lacks authorization gate');
  const unauthorized = await page.request.post('http://127.0.0.1:8765/api/v1/replays',{data:{authorized:false}});
  if (unauthorized.status()!==403) throw new Error('Unauthorized replay was not rejected');
  const invalid = await page.request.post('http://127.0.0.1:8765/api/v1/replays',{data:{authorized:true,transactions:9999}});
  if (invalid.status()!==422) throw new Error('Unbounded replay was not rejected');
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:path.join(output,'mobile.png'),fullPage:true});
  const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth);
  if(overflow)throw new Error('Page overflows the mobile viewport');
  const offline=await browser.newPage();
  await offline.route('**/api/v1/overview',route=>route.abort());
  await offline.goto('http://127.0.0.1:5178/');
  await offline.getByRole('alert').getByText('The backend is unavailable or its evidence could not be read.').waitFor({timeout:15000});
  await offline.close();
  if (errors.length) throw new Error(errors.join('\n'));
  console.log(`Nine views, unauthorized replay, mobile width and backend failure passed. Screenshots: ${output}`);
} finally {await browser.close()}
