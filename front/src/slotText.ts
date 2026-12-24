import { DeliverySlot } from './types';

const timeZone = 'Europe/Riga'; // the shop's time, wherever the browser is
const day = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone });
const time = new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone });

/** For example "Mon 28 Dec, 09:00–12:00"; the staff portal uses the same format. */
export function slotText(slot: DeliverySlot): string {
    const start = new Date(slot.start);
    return `${day.format(start)}, ${time.format(start)}–${time.format(new Date(slot.end))}`;
}
