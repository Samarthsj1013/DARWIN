import {chromium} from '@playwright/test';
import {performance} from 'node:perf_hooks';

const browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 let start=performance.now();
 await page.goto('http://127.0.0.1:5178/',{waitUntil:'domcontentloaded'});
 await page.getByText('Checksum verified').waitFor();
 const overviewMs=performance.now()-start;
 start=performance.now();
 const response=await page.request.get('http://127.0.0.1:8765/api/v1/overview');
 if(!response.ok())throw new Error(`API returned ${response.status()}`);
 const apiMs=performance.now()-start;
 console.log(JSON.stringify({overview_ready_ms:overviewMs,overview_api_ms:apiMs,note:'one local cold browser run; not a scalability benchmark'}));
}finally{await browser.close()}
