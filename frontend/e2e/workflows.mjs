import { chromium } from '@playwright/test';
import { mkdir, mkdtemp } from 'node:fs/promises';
import path from 'node:path';

const root = path.resolve('../artifacts/phase9');
await mkdir(root, {recursive:true});
const output = await mkdtemp(path.join(root,'workflows-'));
const browser = await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page = await browser.newPage({viewport:{width:1440,height:900}});
page.on('dialog',dialog=>dialog.accept());
try {
  await page.goto('http://127.0.0.1:5178/',{waitUntil:'networkidle'});
  await page.getByRole('button',{name:'Streaming Monitor'}).click();
  await page.getByRole('checkbox',{name:'I authorize this offline research replay'}).check();
  const replayResponse=page.waitForResponse(r=>r.url().endsWith('/api/v1/replays')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'Start replay'}).click();
  const replay=await replayResponse;
  if(replay.status()!==202)throw new Error(`Replay returned ${replay.status()}`);
  const replayId=(await replay.json()).job_id;
  await page.getByText('"source_experiment"',{exact:false}).first().waitFor({timeout:180000});
  await page.screenshot({path:path.join(output,'replay.png'),fullPage:true});
  await page.getByRole('button',{name:'Adaptation Studio'}).click();
  await page.getByLabel('OPERATOR').fill('Phase 9 browser verification');
  await page.getByLabel('REASON').fill('Authorized synthetic browser integration test');
  await page.getByRole('checkbox',{name:'I explicitly authorize this offline experiment'}).check();
  const adaptationResponse=page.waitForResponse(r=>r.url().endsWith('/api/v1/adaptations')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'Run adaptation'}).click();
  const adaptation=await adaptationResponse;
  if(adaptation.status()!==202)throw new Error(`Adaptation returned ${adaptation.status()}`);
  const adaptationId=(await adaptation.json()).job_id;
  await page.getByText('"interpretation": "offline synthetic research; recommendation does not promote"',{exact:false}).waitFor({timeout:180000});
  await page.screenshot({path:path.join(output,'adaptation.png'),fullPage:true});
  console.log(`Browser replay ${replayId}; adaptation ${adaptationId}; screenshots ${output}`);
} finally {await browser.close()}
