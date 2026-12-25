import { useState } from 'react';
import axios from 'axios';
import { Box, Grid } from '@mui/material';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Product, Item } from '../types';
import Header from './Header';
import ProductsContainer from './ProductsContainer';
import CartItemsContainer from './CartItemsContainer';
import DeliveryBooking from './DeliveryBooking';
import PlacedOrders from './PlacedOrders';
import LoginForm from './LoginForm';
import RegistrationForm from './RegistrationForm';

// Side by side, each column scrolls on its own; on a phone they are stacked and the page scrolls
const scrollingColumn = { overflow: 'auto', maxHeight: { md: 'calc(100vh - 64px)' } };

export default function Layout() {
  const queryClient = useQueryClient();

  // const [isLoggedIn, setIsLoggedIn] = useState(true);
  // const handleSignOut = () => {
  //   console.log('handleSignOut()');
  //   setIsLoggedIn(false); // update the isLoggedIn state to trigger re-render
  // };

  const { data: token } = useQuery<string>(['token'], {
    select: (data: string) => data,
  });

  const { isLoading: isLoadingProducts, data: products, error: errorProducts } = useQuery<Product[]>(['products'], (): Promise<Product[]> =>
    axios
      .get('http://localhost:8000/api/products/', {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })
      .then((res) => res.data),
    {
      enabled: token !== undefined,
    }
  );

  const { isLoading: isLoadingCartItems, data: items, error: errorCartItems, refetch: refetchCartItems } = useQuery<Item[]>(['cartItems'], (): Promise<Item[]> => {
    return axios
      .get('http://localhost:8000/api/cart/items/', {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      })
      .then((res) => res.data)
  },
    {
      enabled: token !== undefined,
      cacheTime: 0,
    }
  );

  return (
    <>
      <Header />
      {token ? (
        <Grid container spacing={2}>
          <Grid item xs={12} md={8}>
            <Box sx={scrollingColumn}>
              <ProductsContainer products={products} items={items} />
            </Box>
          </Grid>
          <Grid item xs={12} md={4}>
            <Box sx={scrollingColumn}>
              <CartItemsContainer products={products} items={items} />
              {items && items.length > 0 && <DeliveryBooking token={token} />}
              <PlacedOrders token={token} />
            </Box>
          </Grid>
        </Grid>
      ) : (
        <div style={{ display: 'flex', alignItems: 'center', height: '75vh' }}>
          <Grid container spacing={2} style={{ alignItems: 'center' }}>
            <Grid item xs={6} style={{ borderRight: '1px solid #ccc', paddingRight: '1rem' }}>
              <RegistrationForm />
            </Grid>
            <Grid item xs={6} style={{ paddingLeft: '1rem' }}>
              <LoginForm />
            </Grid>
          </Grid>
        </div>
      )}
    </>
  );
};
