import { useState } from 'react';
import axios from 'axios';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, TextField } from '@mui/material';
import { DeliverySlot } from '../types';
import { slotText } from '../slotText';

interface DeliveryBookingProps {
    token: string;
}

function errorText(error: unknown): string {
    const detail = axios.isAxiosError(error) ? error.response?.data?.detail : undefined;
    return typeof detail === 'string' ? detail : 'The delivery could not be booked. Please try again.';
}

export default function DeliveryBooking({ token }: DeliveryBookingProps) {
    const queryClient = useQueryClient();
    const headers = { Authorization: `Bearer ${token}` };
    const [slotId, setSlotId] = useState('');
    const [isSlotMissing, setIsSlotMissing] = useState(false);

    const { data: slots } = useQuery<DeliverySlot[]>(['slots'], () =>
        axios.get('http://localhost:8000/api/slots/', { headers }).then((res) => res.data)
    );

    const { mutate: book, isLoading: isBooking, error, reset } = useMutation(async (id: string) => {
        const { data: cart } = await axios.get('http://localhost:8000/api/orders/', { headers });
        await axios.post(`http://localhost:8000/api/orders/${cart.id}/book/`, { slot_id: Number(id) }, { headers });
    }, {
        // Also after an error: the slot may have filled up in the meantime
        onSettled: () => Promise.all(
            ['cartItems', 'placedOrders', 'slots'].map((key) => queryClient.invalidateQueries([key]))
        ),
    });

    // A chosen slot that has filled up or started is no longer a valid choice
    const chosen = slots?.some((slot) => String(slot.id) === slotId && slot.free > 0) ? slotId : '';

    const handleChange = (value: string) => {
        setSlotId(value);
        setIsSlotMissing(false);
        reset();
    };

    const handleBook = () => {
        if (chosen) {
            book(chosen);
        } else {
            setIsSlotMissing(true);
        }
    };

    return (
        <div style={{ padding: '0.5rem' }}>
            <TextField
                id="delivery-booking-slot"
                select
                label="Delivery time"
                value={chosen}
                onChange={(e) => handleChange(e.target.value)}
                error={isSlotMissing}
                helperText={isSlotMissing ? 'Choose a delivery time.' : ' '}
                fullWidth
                InputLabelProps={{ shrink: true }}
                SelectProps={{ native: true }}
            >
                <option value="">Choose a time</option>
                {slots?.map((slot) => (
                    <option key={slot.id} value={slot.id} disabled={slot.free === 0}>
                        {slotText(slot)}{slot.free === 0 ? ' (full)' : ''}
                    </option>
                ))}
            </TextField>
            <Button id="delivery-booking-button" variant="contained" fullWidth onClick={handleBook} disabled={isBooking}>
                Book delivery
            </Button>
            {error ? <Alert severity="error" style={{ marginTop: '0.5rem' }}>{errorText(error)}</Alert> : null}
        </div>
    );
}
