from datetime import datetime, date
from flask import Blueprint, request, jsonify
from models import db, Station, Train, TrainSchedule, DailySchedule, Seat, Order
from utils import (
    validate_station_code,
    validate_train_number,
    validate_date_format,
    validate_time_format
)

ticket_bp = Blueprint('ticket', __name__)

@ticket_bp.route('/stations', methods=['GET'])
def get_stations():
    try:
        keyword = request.args.get('keyword', '').strip()
        query = Station.query.filter_by(is_active=True)
        
        if keyword:
            if len(keyword) > 50:
                keyword = keyword[:50]
            query = query.filter(
                db.or_(
                    Station.station_name.contains(keyword),
                    Station.station_code.contains(keyword),
                    Station.city.contains(keyword)
                )
            )
        
        stations = query.order_by(Station.station_name).all()
        return jsonify({
            'success': True,
            'data': [station.to_dict() for station in stations]
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取站点列表失败'}), 500

@ticket_bp.route('/search', methods=['GET'])
def search_tickets():
    try:
        departure_station_code = request.args.get('departure_station_code', '').strip().upper()
        arrival_station_code = request.args.get('arrival_station_code', '').strip().upper()
        travel_date = request.args.get('travel_date', '').strip()
        train_number = request.args.get('train_number', '').strip().upper()
        departure_time_start = request.args.get('departure_time_start', '').strip()
        departure_time_end = request.args.get('departure_time_end', '').strip()
        
        if not departure_station_code or not arrival_station_code or not travel_date:
            return jsonify({
                'success': False,
                'message': '出发站、到达站和日期为必填项'
            }), 400
        
        valid, msg = validate_station_code(departure_station_code)
        if not valid:
            return jsonify({'success': False, 'message': '出发站' + msg}), 400
        
        valid, msg = validate_station_code(arrival_station_code)
        if not valid:
            return jsonify({'success': False, 'message': '到达站' + msg}), 400
        
        if departure_station_code == arrival_station_code:
            return jsonify({'success': False, 'message': '出发站和到达站不能相同'}), 400
        
        valid, msg = validate_date_format(travel_date)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        if train_number:
            valid, msg = validate_train_number(train_number)
            if not valid:
                train_number = ''
        
        if departure_time_start:
            valid, msg = validate_time_format(departure_time_start)
            if not valid:
                departure_time_start = ''
        
        if departure_time_end:
            valid, msg = validate_time_format(departure_time_end)
            if not valid:
                departure_time_end = ''
        
        departure_station = Station.query.filter_by(station_code=departure_station_code, is_active=True).first()
        arrival_station = Station.query.filter_by(station_code=arrival_station_code, is_active=True).first()
        
        if not departure_station or not arrival_station:
            return jsonify({
                'success': False,
                'message': '无效的站点代码'
            }), 400
        
        try:
            travel_date_obj = datetime.strptime(travel_date, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({
                'success': False,
                'message': '日期格式错误，请使用YYYY-MM-DD格式'
            }), 400
        
        query = db.session.query(
            TrainSchedule, DailySchedule, Train, Station.label('departure_station'), Station.label('arrival_station')
        ).join(
            DailySchedule, TrainSchedule.id == DailySchedule.schedule_id
        ).join(
            Train, TrainSchedule.train_id == Train.id
        ).join(
            Station, TrainSchedule.departure_station_id == Station.id
        ).join(
            Station.label('arrival_station'), TrainSchedule.arrival_station_id == Station.label('arrival_station').id
        ).filter(
            TrainSchedule.departure_station_id == departure_station.id,
            TrainSchedule.arrival_station_id == arrival_station.id,
            DailySchedule.travel_date == travel_date_obj,
            TrainSchedule.is_active == True,
            Train.is_active == True,
            DailySchedule.is_cancelled == False
        )
        
        if train_number:
            query = query.filter(Train.train_number.contains(train_number))
        
        if departure_time_start:
            query = query.filter(TrainSchedule.departure_time >= departure_time_start)
        
        if departure_time_end:
            query = query.filter(TrainSchedule.departure_time <= departure_time_end)
        
        results = query.order_by(TrainSchedule.departure_time).all()
        
        ticket_list = []
        for schedule, daily_schedule, train, dep_station, arr_station in results:
            ticket_info = schedule.to_dict()
            ticket_info['travel_date'] = travel_date
            ticket_info['available_seats'] = daily_schedule.available_seats
            ticket_info['daily_schedule_id'] = daily_schedule.id
            ticket_info['train_type'] = train.train_type
            ticket_list.append(ticket_info)
        
        return jsonify({
            'success': True,
            'data': ticket_list,
            'count': len(ticket_list)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '查询车票失败'}), 500

@ticket_bp.route('/daily_schedule/<int:daily_schedule_id>/available_seats', methods=['GET'])
def get_available_seats(daily_schedule_id):
    try:
        if daily_schedule_id < 1:
            return jsonify({'success': False, 'message': '无效的班次ID'}), 400
        
        daily_schedule = DailySchedule.query.get(daily_schedule_id)
        if not daily_schedule:
            return jsonify({
                'success': False,
                'message': '未找到对应的班次信息'
            }), 404
        
        if daily_schedule.is_cancelled:
            return jsonify({
                'success': False,
                'message': '该班次已取消'
            }), 400
        
        seats = Seat.query.filter_by(
            daily_schedule_id=daily_schedule_id,
            is_available=True
        ).order_by(Seat.carriage_number, Seat.seat_number).all()
        
        seats_by_type = {}
        for seat in seats:
            seat_type = seat.seat_type
            if seat_type not in seats_by_type:
                seats_by_type[seat_type] = {
                    'seat_type': seat_type,
                    'count': 0,
                    'seats': []
                }
            seats_by_type[seat_type]['count'] += 1
            seats_by_type[seat_type]['seats'].append(seat.to_dict())
        
        return jsonify({
            'success': True,
            'data': {
                'daily_schedule_id': daily_schedule_id,
                'total_available': len(seats),
                'available_seats_by_type': list(seats_by_type.values()),
                'all_available_seats': [seat.to_dict() for seat in seats]
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取座位信息失败'}), 500

@ticket_bp.route('/train/<string:train_number>/timetable', methods=['GET'])
def get_train_timetable(train_number):
    try:
        train_number = train_number.strip().upper()
        valid, msg = validate_train_number(train_number)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        train = Train.query.filter_by(train_number=train_number, is_active=True).first()
        if not train:
            return jsonify({
                'success': False,
                'message': '未找到该车次'
            }), 404
        
        schedules = TrainSchedule.query.filter_by(
            train_id=train.id,
            is_active=True
        ).order_by(TrainSchedule.departure_time).all()
        
        timetable = []
        for schedule in schedules:
            timetable.append({
                'station': schedule.departure_station.station_name if schedule.departure_station else None,
                'station_code': schedule.departure_station.station_code if schedule.departure_station else None,
                'arrival_time': schedule.arrival_time,
                'departure_time': schedule.departure_time,
                'duration': schedule.duration_minutes,
                'price': schedule.price
            })
        
        if schedules and schedules[-1].arrival_station:
            timetable.append({
                'station': schedules[-1].arrival_station.station_name,
                'station_code': schedules[-1].arrival_station.station_code,
                'arrival_time': schedules[-1].arrival_time,
                'departure_time': None,
                'duration': None,
                'price': None
            })
        
        return jsonify({
            'success': True,
            'data': {
                'train_number': train.train_number,
                'train_type': train.train_type,
                'timetable': timetable
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取时刻表失败'}), 500

@ticket_bp.route('/daily_schedule/<int:daily_schedule_id>/availability', methods=['GET'])
def check_availability(daily_schedule_id):
    try:
        if daily_schedule_id < 1:
            return jsonify({'success': False, 'message': '无效的班次ID'}), 400
        
        daily_schedule = DailySchedule.query.get(daily_schedule_id)
        if not daily_schedule:
            return jsonify({
                'success': False,
                'message': '未找到对应的班次信息'
            }), 404
        
        available_count = Seat.query.filter_by(
            daily_schedule_id=daily_schedule_id,
            is_available=True
        ).count()
        
        return jsonify({
            'success': True,
            'data': {
                'daily_schedule_id': daily_schedule_id,
                'travel_date': daily_schedule.travel_date.isoformat(),
                'original_available': daily_schedule.available_seats,
                'current_available': available_count,
                'is_cancelled': daily_schedule.is_cancelled
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '检查余票失败'}), 500
