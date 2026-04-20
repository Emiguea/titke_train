from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Station(db.Model):
    __tablename__ = 'stations'
    
    id = db.Column(db.Integer, primary_key=True)
    station_code = db.Column(db.String(10), unique=True, nullable=False, index=True)
    station_name = db.Column(db.String(50), nullable=False)
    city = db.Column(db.String(50))
    province = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'station_code': self.station_code,
            'station_name': self.station_name,
            'city': self.city,
            'province': self.province,
            'is_active': self.is_active
        }

class Train(db.Model):
    __tablename__ = 'trains'
    
    id = db.Column(db.Integer, primary_key=True)
    train_number = db.Column(db.String(20), unique=True, nullable=False, index=True)
    train_type = db.Column(db.String(20), nullable=False)
    total_seats = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    schedules = db.relationship('TrainSchedule', backref='train', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'train_number': self.train_number,
            'train_type': self.train_type,
            'total_seats': self.total_seats,
            'is_active': self.is_active
        }

class TrainSchedule(db.Model):
    __tablename__ = 'train_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    train_id = db.Column(db.Integer, db.ForeignKey('trains.id'), nullable=False, index=True)
    departure_station_id = db.Column(db.Integer, db.ForeignKey('stations.id'), nullable=False, index=True)
    arrival_station_id = db.Column(db.Integer, db.ForeignKey('stations.id'), nullable=False, index=True)
    departure_time = db.Column(db.String(10), nullable=False)
    arrival_time = db.Column(db.String(10), nullable=False)
    duration_minutes = db.Column(db.Integer)
    price = db.Column(db.Float, default=0.0)
    distance_km = db.Column(db.Float, default=0.0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    departure_station = db.relationship('Station', foreign_keys=[departure_station_id])
    arrival_station = db.relationship('Station', foreign_keys=[arrival_station_id])
    daily_schedules = db.relationship('DailySchedule', backref='schedule', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'train_id': self.train_id,
            'train_number': self.train.train_number if self.train else None,
            'train_type': self.train.train_type if self.train else None,
            'departure_station_id': self.departure_station_id,
            'departure_station_code': self.departure_station.station_code if self.departure_station else None,
            'departure_station_name': self.departure_station.station_name if self.departure_station else None,
            'arrival_station_id': self.arrival_station_id,
            'arrival_station_code': self.arrival_station.station_code if self.arrival_station else None,
            'arrival_station_name': self.arrival_station.station_name if self.arrival_station else None,
            'departure_time': self.departure_time,
            'arrival_time': self.arrival_time,
            'duration_minutes': self.duration_minutes,
            'price': self.price,
            'distance_km': self.distance_km,
            'is_active': self.is_active
        }

class DailySchedule(db.Model):
    __tablename__ = 'daily_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('train_schedules.id'), nullable=False, index=True)
    travel_date = db.Column(db.Date, nullable=False, index=True)
    available_seats = db.Column(db.Integer, default=0)
    is_cancelled = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('schedule_id', 'travel_date'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'schedule_id': self.schedule_id,
            'travel_date': self.travel_date.isoformat() if self.travel_date else None,
            'available_seats': self.available_seats,
            'is_cancelled': self.is_cancelled
        }

class Seat(db.Model):
    __tablename__ = 'seats'
    
    id = db.Column(db.Integer, primary_key=True)
    daily_schedule_id = db.Column(db.Integer, db.ForeignKey('daily_schedules.id'), nullable=False, index=True)
    seat_number = db.Column(db.String(10), nullable=False)
    seat_type = db.Column(db.String(20), default='普通座')
    carriage_number = db.Column(db.Integer, default=1)
    is_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('daily_schedule_id', 'seat_number'),)
    
    def to_dict(self):
        return {
            'id': self.id,
            'daily_schedule_id': self.daily_schedule_id,
            'seat_number': self.seat_number,
            'seat_type': self.seat_type,
            'carriage_number': self.carriage_number,
            'is_available': self.is_available
        }

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(30), unique=True, nullable=False, index=True)
    daily_schedule_id = db.Column(db.Integer, db.ForeignKey('daily_schedules.id'), nullable=False, index=True)
    seat_id = db.Column(db.Integer, db.ForeignKey('seats.id'), nullable=True)
    passenger_name = db.Column(db.String(50), nullable=False)
    passenger_id_card = db.Column(db.String(18), nullable=False)
    passenger_phone = db.Column(db.String(11))
    total_amount = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='待支付')
    payment_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    daily_schedule = db.relationship('DailySchedule', backref='orders')
    seat = db.relationship('Seat', backref='order')
    
    def to_dict(self):
        schedule_data = self.daily_schedule.schedule.to_dict() if self.daily_schedule and self.daily_schedule.schedule else {}
        return {
            'id': self.id,
            'order_number': self.order_number,
            'daily_schedule_id': self.daily_schedule_id,
            'seat_id': self.seat_id,
            'seat_number': self.seat.seat_number if self.seat else None,
            'passenger_name': self.passenger_name,
            'passenger_id_card': self.passenger_id_card,
            'passenger_phone': self.passenger_phone,
            'total_amount': self.total_amount,
            'status': self.status,
            'payment_time': self.payment_time.isoformat() if self.payment_time else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'schedule_info': schedule_data,
            'travel_date': self.daily_schedule.travel_date.isoformat() if self.daily_schedule else None
        }

class TransferOrder(db.Model):
    __tablename__ = 'transfer_orders'
    
    id = db.Column(db.Integer, primary_key=True)
    transfer_order_number = db.Column(db.String(30), unique=True, nullable=False, index=True)
    passenger_name = db.Column(db.String(50), nullable=False)
    passenger_id_card = db.Column(db.String(18), nullable=False)
    passenger_phone = db.Column(db.String(11))
    total_amount = db.Column(db.Float, default=0.0)
    transfer_count = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='待支付')
    payment_time = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    items = db.relationship('TransferOrderItem', backref='transfer_order', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'transfer_order_number': self.transfer_order_number,
            'passenger_name': self.passenger_name,
            'passenger_id_card': self.passenger_id_card,
            'passenger_phone': self.passenger_phone,
            'total_amount': self.total_amount,
            'transfer_count': self.transfer_count,
            'status': self.status,
            'payment_time': self.payment_time.isoformat() if self.payment_time else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'items': [item.to_dict() for item in self.items.order_by(TransferOrderItem.sequence).all()]
        }

class TransferOrderItem(db.Model):
    __tablename__ = 'transfer_order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    transfer_order_id = db.Column(db.Integer, db.ForeignKey('transfer_orders.id'), nullable=False, index=True)
    sequence = db.Column(db.Integer, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False, index=True)
    order_number = db.Column(db.String(30), nullable=False)
    
    order = db.relationship('Order', backref='transfer_item')
    
    def to_dict(self):
        order_data = self.order.to_dict() if self.order else {}
        return {
            'id': self.id,
            'transfer_order_id': self.transfer_order_id,
            'sequence': self.sequence,
            'order_id': self.order_id,
            'order_number': self.order_number,
            'order_info': order_data
        }
