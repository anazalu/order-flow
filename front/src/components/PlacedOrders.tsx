import axios from 'axios';
import { useQuery } from '@tanstack/react-query';
import { Alert, AlertColor, Typography } from '@mui/material';
import { PlacedOrder } from '../types';
import { slotText } from '../slotText';

const POLL_MS = 3000;
// On a phone this column is only about 110 px wide: no icon there, and long words may break
const fitNarrowColumn = {
    overflowWrap: 'anywhere',
    paddingX: { xs: 1, sm: 2 },
    '& .MuiAlert-icon': { display: { xs: 'none', sm: 'flex' } },
};

interface PlacedOrdersProps {
    token: string;
}

function notification(order: PlacedOrder): { severity: AlertColor; text: string } {
    const slot = slotText(order.slot);
    switch (order.status) {
        case 'booked':
            return { severity: 'info', text: `Your booking for ${slot} is waiting for confirmation.` };
        case 'confirmed':
            return { severity: 'success', text: `Your booking for ${slot} is confirmed.` };
        case 'delivered':
            return { severity: 'success', text: 'Your order has been delivered.' };
    }
}

/** The buyer's orders. It polls, so that the staff's confirmations appear without a page reload. */
export default function PlacedOrders({ token }: PlacedOrdersProps) {
    const { data: orders, isError } = useQuery<PlacedOrder[]>(['placedOrders'], () =>
        axios
            .get('http://localhost:8000/api/orders/placed/', { headers: { Authorization: `Bearer ${token}` } })
            .then((res) => res.data),
        { refetchInterval: POLL_MS, retry: false }
    );

    return (
        <section aria-labelledby="placed-orders-title" style={{ padding: '0.5rem' }}>
            <Typography id="placed-orders-title" variant="h6" component="h2" gutterBottom>
                Your orders
            </Typography>
            {isError && <Alert severity="warning">Your orders could not be updated. Trying again…</Alert>}
            {orders?.length === 0 && <Typography>You have no orders yet.</Typography>}
            <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
                {orders?.map((order) => (
                    <li key={order.id} style={{ marginBottom: '1rem', textAlign: 'left' }}>
                        <Typography variant="subtitle1" component="h3">
                            Order {order.id}
                        </Typography>
                        <Typography variant="body2">
                            {order.items.map((item) => `${item.name} x ${item.quantity}`).join(', ')}
                        </Typography>
                        {/* role="status": a screen reader reads the text when it changes */}
                        <Alert role="status" severity={notification(order).severity} sx={fitNarrowColumn}>
                            {notification(order).text}
                        </Alert>
                    </li>
                ))}
            </ul>
        </section>
    );
}
