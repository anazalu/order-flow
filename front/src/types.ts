export interface Product {
    id: number;
    name: string;
    price: number;
    price_full: number;
    image_url: string;
    description: string;
}

export interface Item {
    id: number;
    // order_id: number;
    product_id: number;
    quantity: number;
}

export interface DeliverySlot {
    id: number;
    start: string;
    end: string;
    capacity: number;
    free: number;
}

export interface PlacedOrder {
    id: number;
    status: 'booked' | 'confirmed' | 'delivered';
    created_at: string;
    slot: DeliverySlot;
    items: { product_id: number; name: string; quantity: number }[];
}
