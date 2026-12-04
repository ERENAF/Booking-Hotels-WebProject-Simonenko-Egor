from . import db

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer,primary_key = True)

    username = db.Column(db.String(100),unique = True,nullable = False)
    password_hash = db.Column(db.String(255),nullable = False)
    role = db.Column(db.String(20),nullable = False,default="user")

    rooms = db.relationship("Room",back_populates = "owner")
    bookings = db.relationship("Booking",back_populates="owner")

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role
        }


class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(db.Integer,primary_key = True)
    room_number = db.Column(db.String(20),nullable = False)
    room_type = db.Column(db.String(20),nullable = False)
    price_per_night = db.Column(db.Float, nullable = False)

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id",name="fk_rooms_owner_id"),
        nullable=False,
        index=True
    )
    owner = db.relationship(
        "User",
        back_populates="rooms"
    )
    bookings = db.relationship(
        "Booking",
        back_populates="room",
        cascade = "all,delete-orphan",
        lazy="selectin"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "room_number": self.room_number,
            "room_type": self.room_type,
            "price_per_night": self.price_per_night,
            "owner_id": self.owner_id
        }

class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer,primary_key = True)
    room_id = db.Column(
        db.Integer,
        db.ForeignKey("rooms.id",ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    guest_name = db.Column(db.String(100),nullable = False)
    check_in = db.Column(db.Date,nullable= False)
    check_out = db.Column(db.Date, nullable = False)

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id",name="fk_bookings_owner_id"),
        nullable=False,
        index=True
    )

    owner = db.relationship(
        "User",
        back_populates="bookings"
    )

    room = db.relationship("Room", back_populates = "bookings")

    def to_dict(self):
        return {
            "id": self.id,
            "room_id": self.room_id,
            "guest_name": self.guest_name,
            "check_in": self.check_in.isoformat(),
            "check_out": self.check_out.isoformat(),
            "owner_id": self.owner_id
        }
