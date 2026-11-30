/* global document */
import { chromium } from '@playwright/test';
import { mkdir, mkdtemp } from 'node:fs/promises';
import path from 'node:path';

const root=path.resolve('../artifacts/phase9');
await mkdir(root,{recursive:true});
const output=await mkdtemp(path.join(root,'lifecycle-browser-'));
const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1440,height:900}});
page.on('dialog',dialog=>dialog.accept());
try{
 await page.goto('http://127.0.0.1:5178/',{waitUntil:'networkidle'});
 await page.getByRole('button',{name:'Model Registry'}).click();
 await page.getByLabel('OPERATOR').fill('Phase 9 browser verification');
 await page.getByLabel('Explicitly authorize simulation actions').check();
 await page.getByLabel('REASON').fill('Authorized isolated browser lifecycle verification');
 for(const [action,target] of [['promotion','3f8d985fa65d483a88d5f1fab76565c3'],['rollback','cf9afcb3247f410b85d8e0b43a3a83b3']]){
   await page.getByLabel('MODEL ID').fill(target);
   const request=page.waitForResponse(r=>r.url().endsWith('/registry/simulation/requests')&&r.request().method()==='POST');
   await page.getByRole('button',{name:`Request ${action}`}).click();
   const created=await request;if(!created.ok())throw new Error(`Request ${action} failed: ${created.status()}`);
   const id=(await created.json()).request_id;
   await page.waitForFunction(value=>Array.from(document.querySelectorAll('input')).some(input=>input.value===value),id);
   const decision=page.waitForResponse(r=>r.url().endsWith(`/requests/${id}/decision`)&&r.request().method()==='POST');
   await page.getByRole('button',{name:'Approve',exact:true}).click();
   if(!(await decision).ok())throw new Error(`Approval ${action} failed`);
   const execution=page.waitForResponse(r=>r.url().endsWith(`/requests/${id}/execute`)&&r.request().method()==='POST');
   await page.getByRole('button',{name:'Execute simulation'}).click();
   const done=await execution;if(!done.ok())throw new Error(`Execution ${action} failed`);
   if((await done.json()).active!==target)throw new Error(`Unexpected ${action} target`);
   console.log(`${action}: ${id}`);
 }
 await page.screenshot({path:path.join(output,'registry.png'),fullPage:true});
 console.log(`Browser isolated promotion and rollback completed; screenshot ${output}`);
}finally{await browser.close()}
