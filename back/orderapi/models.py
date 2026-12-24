from django.db import models
from django.contrib.auth.models import AbstractBaseUser, UserManager, User

class Product(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    price_full = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    image_url = models.CharField(max_length=255)
    description = models.CharField(max_length=255)
    class Meta:
        db_table = "products"

class DeliverySlotQuerySet(models.QuerySet):
    def with_booked_count(self):
        return self.annotate(booked_count=models.Count('orders'))

class DeliverySlot(models.Model):
    id = models.AutoField(primary_key=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    capacity = models.PositiveIntegerField()

    objects = DeliverySlotQuerySet.as_manager()

    class Meta:
        db_table = "delivery_slots"

    @property
    def free(self):
        # with_booked_count() saves one query per slot in lists
        booked = getattr(self, 'booked_count', None)
        if booked is None:
            booked = self.orders.count()
        return max(self.capacity - booked, 0)

class Order(models.Model):
    # The life cycle: new (the cart) -> booked -> confirmed -> delivered
    NEW = 'new'
    BOOKED = 'booked'
    CONFIRMED = 'confirmed'
    DELIVERED = 'delivered'

    id = models.AutoField(primary_key=True)
    user_id = models.ForeignKey(User, db_column='user_id', on_delete=models.CASCADE)
    status = models.CharField(max_length=255)
    slot = models.ForeignKey(DeliverySlot, null=True, blank=True, related_name='orders', on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True, blank=True)
    class Meta:
        db_table = "orders"

class CartItem(models.Model):
    id = models.AutoField(primary_key=True)
    order_id = models.ForeignKey(Order, db_column='order_id', on_delete=models.CASCADE)
    product_id = models.ForeignKey(Product, db_column='product_id', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    class Meta:
        db_table = "orderitems"
