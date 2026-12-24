"""Delivery slots, booking and the staff side of the order life cycle."""
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import CartItem, DeliverySlot, Order
from .serializers import BookingSerializer, DeliverySlotSerializer, PlacedOrderSerializer, StaffOrderSerializer

MAX_ID = 2147483647  # the largest value of a PostgreSQL integer column


class ApiError(APIException):
    """An error response with a stable code for clients and a text for people."""

    def __init__(self, status_code, code, detail):
        super().__init__({'code': code, 'detail': detail})
        self.status_code = status_code


def order_not_found():
    return ApiError(status.HTTP_404_NOT_FOUND, 'order_not_found', 'Order not found.')


def conflict(code, detail):
    return ApiError(status.HTTP_409_CONFLICT, code, detail)


def invalid_request(detail):
    return ApiError(status.HTTP_400_BAD_REQUEST, 'invalid_request', detail)


def validate(serializer):
    if not serializer.is_valid():
        raise invalid_request(' '.join(
            f'{field}: {error}' for field, errors in serializer.errors.items() for error in errors))
    return serializer.validated_data


def lock_order(queryset, pk):
    """Locks the order until the end of the transaction, so that two requests can't both change its status."""
    order = queryset.select_for_update().filter(pk=pk).first() if pk <= MAX_ID else None
    if order is None:
        raise order_not_found()
    return order


def require_status(order, expected):
    if order.status != expected:
        raise conflict('wrong_status', f'The order is "{order.status}", but it must be "{expected}".')


def placed_orders():
    """The orders that are no longer carts, newest first, with everything the serializers need."""
    return Order.objects.exclude(status=Order.NEW).select_related('user_id').prefetch_related(
        Prefetch('slot', queryset=DeliverySlot.objects.with_booked_count()),
        Prefetch('cartitem_set', queryset=CartItem.objects.select_related('product_id').order_by('id')),
    ).order_by('-id')


class SlotList(APIView):
    def get(self, request):
        slots = DeliverySlot.objects.with_booked_count().filter(start__gt=timezone.now()).order_by('start', 'id')
        return Response(DeliverySlotSerializer(slots, many=True).data)


class PlacedOrderList(APIView):
    def get(self, request):
        return Response(PlacedOrderSerializer(placed_orders().filter(user_id=request.user), many=True).data)


class BookOrder(APIView):
    @transaction.atomic
    def post(self, request, pk):
        order = lock_order(Order.objects.filter(user_id=request.user), pk)
        slot_id = validate(BookingSerializer(data=request.data))['slot_id']
        # The lock makes simultaneous bookings of one slot wait for each other, so it can't be overbooked
        slot = DeliverySlot.objects.select_for_update().filter(pk=slot_id).first() if 0 < slot_id <= MAX_ID else None
        if slot is None:
            raise invalid_request('slot_id: There is no such delivery slot.')

        require_status(order, Order.NEW)
        if not order.cartitem_set.exists():
            raise conflict('cart_empty', 'The cart is empty.')
        if slot.start <= timezone.now():
            raise conflict('slot_in_past', 'This delivery slot has already started.')
        if slot.free == 0:
            raise conflict('slot_full', 'This delivery slot is full.')

        order.slot = slot
        order.status = Order.BOOKED
        order.save(update_fields=['slot', 'status'])
        return Response(PlacedOrderSerializer(placed_orders().get(pk=order.pk)).data)


class StaffView(APIView):
    # The staff portal has no login
    authentication_classes = []
    permission_classes = [AllowAny]


class StaffOrderList(StaffView):
    def get(self, request):
        return Response(StaffOrderSerializer(placed_orders(), many=True).data)


class StaffStatusChange(StaffView):
    from_status = None
    to_status = None

    @transaction.atomic
    def post(self, request, pk):
        order = lock_order(Order.objects.all(), pk)
        require_status(order, self.from_status)
        order.status = self.to_status
        order.save(update_fields=['status'])
        return Response(StaffOrderSerializer(placed_orders().get(pk=order.pk)).data)


class ConfirmBooking(StaffStatusChange):
    from_status = Order.BOOKED
    to_status = Order.CONFIRMED


class ConfirmDelivery(StaffStatusChange):
    from_status = Order.CONFIRMED
    to_status = Order.DELIVERED


class StaffSlotCreate(StaffView):
    def post(self, request):
        serializer = DeliverySlotSerializer(data=request.data)
        validate(serializer)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
