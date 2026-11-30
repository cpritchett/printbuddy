import { describe, expect, it } from 'vitest';
import { screen, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { server } from '../mocks/server';
import { render } from '../utils';
import { PrintersPage } from '../../pages/PrintersPage';

describe('Rinkhals ACE display', () => {
  it('shows four numbered slots without controls', async () => {
    server.use(
      http.get('/api/v1/printers/', () => HttpResponse.json([{
        id: 73, name: 'Kobra S1', provider: 'klipper', model: 'Anycubic Kobra S1',
        serial_number: 'PRIVATEER', ip_address: '192.0.2.73', access_code: 'unused',
        enabled: true, auto_archive: true,
      }])),
      http.get('/api/v1/queue/', () => HttpResponse.json([])),
      http.get('/api/v1/printers/:id/status', () => HttpResponse.json({
        connected: true, state: 'IDLE', temperatures: { nozzle: 25, bed: 25 }, vt_tray: [],
        ams: [{ id: 0, name: 'ACE 1', module_type: 'rinkhals_ace', tray: [
          { id: 0, tray_type: 'PETG', tray_color: 'FFFFFFFF', remain: -1, state: 10 },
          { id: 1, tray_type: null, tray_color: null, remain: -1, state: 9 },
          { id: 2, tray_type: 'PETG', tray_color: 'F40031FF', remain: -1, state: 11, active: true },
          { id: 3, tray_type: 'PLA', tray_color: '9E9E9EFF', remain: -1, state: 10 },
        ] }],
      })),
    );

    render(<PrintersPage />);
    const label = await screen.findByText('ACE 1');
    const unit = label.closest('.rounded-lg') as HTMLElement;
    expect(within(unit).getAllByText('PETG')).toHaveLength(2);
    expect(within(unit).getByText('PLA')).toBeInTheDocument();
    expect(within(unit).getByText('Empty')).toBeInTheDocument();
    for (const slot of ['1', '2', '3', '4']) {
      expect(within(unit).getByText(slot)).toBeInTheDocument();
    }
    expect(unit.querySelectorAll('button')).toHaveLength(0);
    expect(unit.querySelectorAll('.ring-bambu-green')).toHaveLength(1);
  });
});
