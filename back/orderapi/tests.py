from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as dt_timezone
from threading import Barrier
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import CartItem, DeliverySlot, Order, Product

ALL_STATUSES = [Order.NEW, Order.BOOKED, Order.CONFIRMED, Order.DELIVERED]


def client_of(user):
    """A client with a real token, so that the JWT authentication is tested too."""
    client = APIClient()
    response = client.post('/api/token/', {'username': user.username, 'password': 'secret'})
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return client


def create_buyer(name):
    return User.objects.create_user(name, password='secret')


def create_product(name='Table'):
    return Product.objects.create(name=name, price=10, image_url='', description='')


def create_slot(capacity=5, starts_in=timedelta(days=1)):
    start = timezone.now() + starts_in
    return DeliverySlot.objects.create(start=start, end=start + timedelta(hours=3), capacity=capacity)


def create_order(user, product, status=Order.NEW, slot=None):
    order = Order.objects.create(user_id=user, status=status, slot=slot)
    CartItem.objects.create(order_id=order, product_id=product, quantity=2)
    return order


class ApiTestCase(TestCase):
    def setUp(self):
        self.buyer = create_buyer('buyer')
        self.other_buyer = create_buyer('other')
        self.client = client_of(self.buyer)
        self.staff = APIClient()  # no login
        self.product = create_product()
        self.slot = create_slot()

    def order(self, status=Order.NEW, user=None):
        return create_order(user or self.buyer, self.product, status, None if status == Order.NEW else self.slot)

    def book(self, order_id, slot_id):
        return self.client.post(f'/api/orders/{order_id}/book/', {'slot_id': slot_id}, format='json')

    def assert_error(self, response, status_code, code):
        self.assertEqual((response.status_code, response.data.get('code')), (status_code, code), response.data)
        self.assertEqual(set(response.json()), {'code', 'detail'})


class CartTest(ApiTestCase):
    def test_a_booked_order_is_no_longer_the_cart(self):
        booked = self.order(Order.BOOKED)
        response = self.client.post('/api/cart/items/', {'product_id': self.product.id, 'quantity': 1})
        self.assertEqual(response.status_code, 201)
        cart = self.client.get('/api/orders/').data
        self.assertNotEqual(cart['id'], booked.id)
        self.assertEqual(cart['status'], Order.NEW)
        self.assertEqual(booked.cartitem_set.count(), 1)

    def test_the_same_cart_is_returned_every_time(self):
        self.assertEqual(self.client.get('/api/orders/').data['id'], self.client.get('/api/orders/').data['id'])

    def test_own_cart_items_can_be_changed_and_deleted(self):
        url = f'/api/cart/items/{self.order().cartitem_set.get().id}/'
        response = self.client.put(url, {'product_id': self.product.id, 'quantity': 3})
        self.assertEqual((response.status_code, response.data['quantity']), (200, 3))
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_other_peoples_and_booked_items_are_not_found(self):
        for order in [self.order(user=self.other_buyer), self.order(Order.BOOKED)]:
            item = order.cartitem_set.get()
            url = f'/api/cart/items/{item.id}/'
            with self.subTest(user=order.user_id.username, status=order.status):
                self.assertEqual(self.client.get(url).status_code, 404)
                body = {'product_id': self.product.id, 'quantity': 9}
                self.assertEqual(self.client.put(url, body).status_code, 404)
                self.assertEqual(self.client.delete(url).status_code, 404)
                item.refresh_from_db()
                self.assertEqual(item.quantity, 2)


class SlotTest(ApiTestCase):
    def test_lists_future_slots_with_free_places_including_full_ones(self):
        create_slot(starts_in=timedelta(minutes=-1))
        full = create_slot(capacity=1, starts_in=timedelta(hours=1))
        create_order(self.other_buyer, self.product, Order.BOOKED, full)
        slots = self.client.get('/api/slots/').data
        self.assertEqual([(s['id'], s['capacity'], s['free']) for s in slots],
                         [(full.id, 1, 0), (self.slot.id, 5, 5)])

    def test_staff_create_a_slot(self):
        body = {'start': '2099-01-01T07:00:00Z', 'end': '2099-01-01T10:00:00Z', 'capacity': 1}
        response = self.staff.post('/api/staff/slots/', body, format='json')
        self.assertEqual(response.status_code, 201)
        slot_id = response.json()['id']
        self.assertEqual(response.json(), {'id': slot_id, 'free': 1, **body})

    def test_invalid_slots_are_rejected(self):
        valid = {'start': '2099-01-01T07:00:00Z', 'end': '2099-01-01T10:00:00Z', 'capacity': 1}
        cases = [
            {},
            {**valid, 'capacity': 0},
            {**valid, 'start': 'tomorrow'},
            {**valid, 'start': '2020-01-01T07:00:00Z'},
            {**valid, 'end': valid['start']},
        ]
        for body in cases:
            with self.subTest(body=body):
                self.assert_error(self.staff.post('/api/staff/slots/', body, format='json'), 400, 'invalid_request')
        self.assertEqual(DeliverySlot.objects.count(), 1)

    def test_seed_slots_adds_a_week_of_riga_windows_once(self):
        DeliverySlot.objects.all().delete()
        now = datetime(2026, 12, 28, 8, 0, tzinfo=dt_timezone.utc)  # Monday 10:00 in Riga
        with mock.patch('django.utils.timezone.now', return_value=now):
            call_command('seed_slots', verbosity=0, stdout=mock.Mock())
            call_command('seed_slots', verbosity=0, stdout=mock.Mock())
        slots = DeliverySlot.objects.order_by('start')
        self.assertEqual(len(slots), 2 + 7 * 3)  # the 09:00 window has already started today
        self.assertEqual(slots[0].start, datetime(2026, 12, 28, 10, 0, tzinfo=dt_timezone.utc))
        self.assertEqual(slots[2].start, datetime(2026, 12, 29, 7, 0, tzinfo=dt_timezone.utc))


class BookingTest(ApiTestCase):
    def test_books_a_slot(self):
        order = self.order()
        response = self.book(order.id, self.slot.id)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {'id', 'status', 'created_at', 'slot', 'items'})
        self.assertEqual((body['id'], body['status']), (order.id, 'booked'))
        self.assertEqual((body['slot']['id'], body['slot']['free']), (self.slot.id, 4))
        self.assertEqual(body['items'], [{'product_id': self.product.id, 'name': 'Table', 'quantity': 2}])

    def test_invalid_slot_ids_are_rejected(self):
        order = self.order()
        for body in [{}, {'slot_id': None}, {'slot_id': 'x'}, {'slot_id': 0}, {'slot_id': 999999}, {'slot_id': 10 ** 20}]:
            with self.subTest(body=body):
                response = self.client.post(f'/api/orders/{order.id}/book/', body, format='json')
                self.assert_error(response, 400, 'invalid_request')

    def test_unknown_and_other_peoples_orders_are_not_found(self):
        for order_id in [999999, 10 ** 20, self.order(user=self.other_buyer).id]:
            with self.subTest(order_id=order_id):
                self.assert_error(self.book(order_id, self.slot.id), 404, 'order_not_found')

    def test_an_empty_cart_is_rejected(self):
        order = Order.objects.create(user_id=self.buyer, status=Order.NEW)
        self.assert_error(self.book(order.id, self.slot.id), 409, 'cart_empty')

    def test_a_past_slot_is_rejected(self):
        order = self.order()
        past = create_slot(starts_in=timedelta(seconds=-1))
        self.assert_error(self.book(order.id, past.id), 409, 'slot_in_past')

    def test_a_full_slot_is_rejected(self):
        slot = create_slot(capacity=1)
        create_order(self.other_buyer, self.product, Order.BOOKED, slot)
        order = self.order()
        self.assert_error(self.book(order.id, slot.id), 409, 'slot_full')
        order.refresh_from_db()
        self.assertEqual((order.status, order.slot), (Order.NEW, None))


class LifeCycleTest(ApiTestCase):
    def test_every_status_and_action(self):
        actions = {
            'book': (Order.NEW, Order.BOOKED, lambda pk: self.book(pk, self.slot.id)),
            'confirm': (Order.BOOKED, Order.CONFIRMED, lambda pk: self.staff.post(f'/api/staff/orders/{pk}/confirm/')),
            'deliver': (Order.CONFIRMED, Order.DELIVERED, lambda pk: self.staff.post(f'/api/staff/orders/{pk}/deliver/')),
        }
        for action, (allowed_from, to, perform) in actions.items():
            for status in ALL_STATUSES:
                with self.subTest(action=action, status=status):
                    order = self.order(status)
                    response = perform(order.id)
                    order.refresh_from_db()
                    if status == allowed_from:
                        self.assertEqual((response.status_code, response.data['status']), (200, to))
                        self.assertEqual(order.status, to)
                    else:
                        self.assert_error(response, 409, 'wrong_status')
                        self.assertEqual(order.status, status)

    def test_staff_actions_on_unknown_orders(self):
        for action in ['confirm', 'deliver']:
            for order_id in [999999, 10 ** 20]:
                with self.subTest(action=action, order_id=order_id):
                    response = self.staff.post(f'/api/staff/orders/{order_id}/{action}/')
                    self.assert_error(response, 404, 'order_not_found')


class OrderListTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.order()
        self.own = [self.order(status) for status in ALL_STATUSES[1:]]
        self.others = self.order(Order.BOOKED, self.other_buyer)

    def test_buyers_see_their_own_placed_orders(self):
        orders = self.client.get('/api/orders/placed/').data
        self.assertEqual([o['id'] for o in orders], [o.id for o in reversed(self.own)])

    def test_staff_see_all_placed_orders_with_the_buyer(self):
        orders = self.staff.get('/api/staff/orders/').data
        self.assertEqual([o['id'] for o in orders], [self.others.id] + [o.id for o in reversed(self.own)])
        self.assertEqual(orders[0]['buyer'], 'other')

    def test_the_number_of_queries_does_not_grow_with_the_orders(self):
        with self.assertNumQueries(3):
            self.staff.get('/api/staff/orders/')


class StaffPortalTest(TestCase):
    def test_the_portal_opens_without_login(self):
        response = self.client.get('/staff/')
        self.assertContains(response, '<title>Orders - OrderFlow Staff</title>')


class AuthenticationTest(ApiTestCase):
    def test_buyer_endpoints_need_a_token(self):
        anonymous = APIClient()
        for method, url in [('get', '/api/slots/'), ('get', '/api/orders/placed/'), ('post', '/api/orders/1/book/')]:
            with self.subTest(url=url):
                self.assertEqual(getattr(anonymous, method)(url).status_code, 401)


class LastPlaceTest(TransactionTestCase):
    """Needs real transactions, because the two bookings run at the same time."""

    def test_only_one_of_two_simultaneous_bookings_gets_the_last_place(self):
        product = create_product()
        buyers = [create_buyer('first'), create_buyer('second')]
        for _ in range(10):
            slot = create_slot(capacity=1)
            bookings = [(client_of(buyer), create_order(buyer, product)) for buyer in buyers]
            barrier = Barrier(2)

            def book(booking):
                client, order = booking
                try:
                    barrier.wait(timeout=10)
                    response = client.post(f'/api/orders/{order.id}/book/', {'slot_id': slot.id}, format='json')
                    return response.status_code, response.data.get('code')
                finally:
                    connection.close()

            with ThreadPoolExecutor(2) as pool:
                results = sorted(pool.map(book, bookings), key=lambda result: result[0])
            self.assertEqual(results, [(200, None), (409, 'slot_full')])
            self.assertEqual(slot.orders.count(), 1)
