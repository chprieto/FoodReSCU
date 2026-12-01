import uuid
from datetime import datetime, timedelta
from pydantic import BaseModel, Field, field_serializer
from enum import Enum



class Status(str, Enum):
    UPCOMING = "UPCOMING"
    ACTIVE = "ACTIVE"
    RESERVED = "RESERVED"
    PICKED_UP = "PICKED_UP"
    OLD = "OLD"

ACTIVE_TIME = timedelta(hours = 1)
OLD_TIME = timedelta(hours = 3)


def serialize_local_time(value: datetime | None) -> str | None:
    """Attach the server's UTC offset when serializing naive timestamps to JSON."""
    return value.astimezone().isoformat() if value else None


class Order(BaseModel):
    item: str
    time_made: datetime = Field(default_factory=datetime.now)
    order_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    time_reserved: datetime | None = None
    reserved_by: str | None  = None
    status: Status = Status.UPCOMING

    # Timestamps are naive server-local times internally. In JSON responses, attach the
    # server's UTC offset so browsers in any timezone compute the correct age.
    @field_serializer("time_made", "time_reserved", when_used="json")
    def _serialize_time(self, value: datetime | None):
        return serialize_local_time(value)

    def get_time_active(self):
        return datetime.now() - self.time_made

    def activate(self):
        if self.status == Status.UPCOMING and self.get_time_active() >= ACTIVE_TIME:
            self.status = Status.ACTIVE
            return True
        return False

    def reserve(self, reserved_by: str):
        if self.status == Status.ACTIVE:
            self.status = Status.RESERVED
            self.reserved_by = reserved_by
            self.time_reserved = datetime.now()
            return True
        return False

    def pick_up(self):
        if self.status == Status.RESERVED:
            self.status = Status.PICKED_UP
            return True
        return False

    def set_old(self):
        if self.status != Status.PICKED_UP and self.get_time_active() >= OLD_TIME:
            self.status = Status.OLD
            return True
        return False


class OrderList():
    def __init__(self, expected_status: Status):
        self.order_list: list[Order] = []
        self.expected_status = expected_status
    
    def __iter__(self):
        return iter(self.order_list)

    def add_order(self, order: Order):
        if self.expected_status == order.status:
            self.order_list.append(order)
            return True
        return False
    
    def remove_order(self, order: Order):
        if order in self.order_list:
            self.order_list.remove(order)
            return order
        
        # will need more error checking code here in the future, for notifying frontend removal has failed
        return None

    def get_order_by_id(self, target_id: uuid.UUID):
        target = next((order for order in self.order_list if order.order_id == target_id), None)
        return target

    def get_length(self):
        return len(self.order_list)