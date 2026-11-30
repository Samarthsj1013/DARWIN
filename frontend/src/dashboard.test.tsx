// @vitest-environment jsdom
import {afterEach, describe, expect, it, vi} from 'vitest';
import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {Dashboard} from './main';

afterEach(()=>{cleanup();vi.unstubAllGlobals()});
const overview={reference:{model_id:'test-reference',sha256:'abc',integrity_verified:true,designation:'research reference',source_experiment:'fixture',features:['amount']},limitations:['Detector reliability failed'],active_model:null,active_model_status:'simulation',application_status:'in progress'};
function setup(){return render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><Dashboard/></QueryClientProvider>)}
describe('dashboard',()=>{
 it('renders returned reference and research limitations',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>overview}));
   setup();
   expect(await screen.findByText('test-reference')).toBeTruthy();
   expect(screen.getByText('Detector reliability failed')).toBeTruthy();
   expect(screen.getByText('Checksum verified')).toBeTruthy();
 });
 it('requires authorization before starting a replay',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:true,json:async()=>overview}));
   setup();await screen.findByText('test-reference');
   fireEvent.click(screen.getByRole('button',{name:/Streaming Monitor/}));
   const button=screen.getByRole('button',{name:'Start replay'}) as HTMLButtonElement;
   expect(button.disabled).toBe(true);
   fireEvent.click(screen.getByRole('checkbox',{name:'I authorize this offline research replay'}));
   expect(button.disabled).toBe(false);
 });
 it('shows a backend error instead of success data',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new Error('offline')));
   setup();
   await waitFor(()=>expect(screen.getByRole('alert').textContent).toContain('backend is unavailable'),{timeout:4000});
   expect(screen.queryByText('Checksum verified')).toBeNull();
 });
});
