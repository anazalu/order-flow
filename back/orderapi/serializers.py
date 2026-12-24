from django.utils import timezone
from rest_framework import serializers
from .models import Product, User, Order, CartItem, DeliverySlot

class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ['id', 'name', 'price','price_full', 'image_url', 'description']

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password']
    
    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user

class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ['id', 'user_id', 'status', 'created_at']

class CartItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = CartItem
        fields = ['id', 'product_id', 'quantity']

class DeliverySlotSerializer(serializers.ModelSerializer):
    capacity = serializers.IntegerField(min_value=1, max_value=2147483647)
    free = serializers.IntegerField(read_only=True)

    class Meta:
        model = DeliverySlot
        fields = ['id', 'start', 'end', 'capacity', 'free']

    def validate_start(self, start):
        if start <= timezone.now():
            raise serializers.ValidationError('The slot must start in the future.')
        return start

    def validate(self, slot):
        if slot['end'] <= slot['start']:
            raise serializers.ValidationError({'end': 'The slot must end after it starts.'})
        return slot

class BookingSerializer(serializers.Serializer):
    slot_id = serializers.IntegerField()

class PlacedItemSerializer(serializers.ModelSerializer):
    # The foreign key field itself is called product_id, so its raw value is product_id_id
    product_id = serializers.IntegerField(source='product_id_id')
    name = serializers.CharField(source='product_id.name')

    class Meta:
        model = CartItem
        fields = ['product_id', 'name', 'quantity']

class PlacedOrderSerializer(serializers.ModelSerializer):
    slot = DeliverySlotSerializer()
    items = PlacedItemSerializer(source='cartitem_set', many=True)

    class Meta:
        model = Order
        fields = ['id', 'status', 'created_at', 'slot', 'items']

class StaffOrderSerializer(PlacedOrderSerializer):
    buyer = serializers.CharField(source='user_id.username')

    class Meta(PlacedOrderSerializer.Meta):
        fields = PlacedOrderSerializer.Meta.fields + ['buyer']
