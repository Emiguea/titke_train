from datetime import datetime, date
from flask import Blueprint, request, jsonify
from models import db, Station, Train, TrainSchedule, DailySchedule, Seat, Order
from utils import (
    validate_station_code,
    validate_train_number,
    validate_date_format,
    validate_time_format,
    search_transfer_tickets,
    MIN_TRANSFER_MINUTES,
    MAX_TRANSFER_COUNT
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

@ticket_bp.route('/transfer/search', methods=['GET'])
def search_transfer():
    try:
        departure_station_code = request.args.get('departure_station_code', '').strip().upper()
        arrival_station_code = request.args.get('arrival_station_code', '').strip().upper()
        travel_date = request.args.get('travel_date', '').strip()
        max_transfers = request.args.get('max_transfers', str(MAX_TRANSFER_COUNT)).strip()
        earliest_departure = request.args.get('earliest_departure', '').strip()
        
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
        
        try:
            max_transfers_int = int(max_transfers)
            if max_transfers_int < 0 or max_transfers_int > 3:
                max_transfers_int = MAX_TRANSFER_COUNT
        except ValueError:
            max_transfers_int = MAX_TRANSFER_COUNT
        
        if earliest_departure:
            valid, msg = validate_time_format(earliest_departure)
            if not valid:
                earliest_departure = None
        
        dep_station = Station.query.filter_by(station_code=departure_station_code, is_active=True).first()
        arr_station = Station.query.filter_by(station_code=arrival_station_code, is_active=True).first()
        
        if not dep_station or not arr_station:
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
        
        transfer_paths = search_transfer_tickets(
            departure_station_code=departure_station_code,
            arrival_station_code=arrival_station_code,
            travel_date=travel_date_obj,
            max_transfers=max_transfers_int,
            earliest_departure=earliest_departure
        )
        
        direct_query = db.session.query(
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
            TrainSchedule.departure_station_id == dep_station.id,
            TrainSchedule.arrival_station_id == arr_station.id,
            DailySchedule.travel_date == travel_date_obj,
            TrainSchedule.is_active == True,
            Train.is_active == True,
            DailySchedule.is_cancelled == False
        )
        
        if earliest_departure:
            direct_query = direct_query.filter(TrainSchedule.departure_time >= earliest_departure)
        
        direct_results = direct_query.order_by(TrainSchedule.departure_time).all()
        
        direct_paths = []
        for schedule, daily_schedule, train, dep, arr in direct_results:
            direct_paths.append({
                'legs': [{
                    'schedule_id': schedule.id,
                    'daily_schedule_id': daily_schedule.id,
                    'train_number': schedule.train.train_number if schedule.train else None,
                    'train_type': schedule.train.train_type if schedule.train else None,
                    'departure_station_name': dep.station_name,
                    'departure_station_code': dep.station_code,
                    'arrival_station_name': arr.station_name,
                    'arrival_station_code': arr.station_code,
                    'departure_time': schedule.departure_time,
                    'arrival_time': schedule.arrival_time,
                    'duration_minutes': schedule.duration_minutes,
                    'price': schedule.price,
                    'available_seats': daily_schedule.available_seats,
                    'travel_date': travel_date
                }],
                'transfer_count': 0,
                'total_duration_minutes': schedule.duration_minutes,
                'total_price': schedule.price,
                'first_departure_time': schedule.departure_time,
                'last_arrival_time': schedule.arrival_time,
                'transfers': [],
                'is_direct': True
            })
        
        all_transfers = direct_paths + transfer_paths
        
        all_transfers.sort(key=lambda x: (
            x['transfer_count'],
            x['total_duration_minutes'],
            x['total_price']
        ))
        
        return jsonify({
            'success': True,
            'data': {
                'departure_station': {
                    'code': dep_station.station_code,
                    'name': dep_station.station_name
                },
                'arrival_station': {
                    'code': arr_station.station_code,
                    'name': arr_station.station_name
                },
                'travel_date': travel_date,
                'min_transfer_minutes': MIN_TRANSFER_MINUTES,
                'max_transfers': max_transfers_int,
                'routes': all_transfers,
                'direct_count': len(direct_paths),
                'transfer_count': len(transfer_paths),
                'total_count': len(all_transfers)
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '查询中转票失败'}), 500

@ticket_bp.route('/transfer/route/<path:route_key>', methods=['GET'])
def get_transfer_route_detail(route_key):
    try:
        import json
        from urllib.parse import unquote
        
        decoded_key = unquote(route_key)
        route_data = json.loads(decoded_key)
        
        if not isinstance(route_data, list) or len(route_data) == 0:
            return jsonify({'success': False, 'message': '无效的路线数据'}), 400
        
        enriched_legs = []
        for leg in route_data:
            daily_schedule_id = leg.get('daily_schedule_id')
            if not daily_schedule_id:
                continue
            
            daily_schedule = DailySchedule.query.get(daily_schedule_id)
            if not daily_schedule:
                continue
            
            schedule = daily_schedule.schedule
            if not schedule:
                continue
            
            dep_station = schedule.departure_station
            arr_station = schedule.arrival_station
            train = schedule.train
            
            seat_count = Seat.query.filter_by(
                daily_schedule_id=daily_schedule_id,
                is_available=True
            ).count()
            
            enriched_leg = {
                'schedule_id': schedule.id,
                'daily_schedule_id': daily_schedule_id,
                'train_number': train.train_number if train else None,
                'train_type': train.train_type if train else None,
                'departure_station_name': dep_station.station_name if dep_station else None,
                'departure_station_code': dep_station.station_code if dep_station else None,
                'arrival_station_name': arr_station.station_name if arr_station else None,
                'arrival_station_code': arr_station.station_code if arr_station else None,
                'departure_time': schedule.departure_time,
                'arrival_time': schedule.arrival_time,
                'duration_minutes': schedule.duration_minutes,
                'price': schedule.price,
                'available_seats': seat_count,
                'is_cancelled': daily_schedule.is_cancelled
            }
            enriched_legs.append(enriched_leg)
        
        if len(enriched_legs) == 0:
            return jsonify({'success': False, 'message': '未找到有效的路线'}), 404
        
        transfers = []
        if len(enriched_legs) > 1:
            for i in range(len(enriched_legs) - 1):
                prev_leg = enriched_legs[i]
                next_leg = enriched_legs[i + 1]
                
                prev_arr = datetime.strptime(prev_leg['arrival_time'], '%H:%M')
                next_dep = datetime.strptime(next_leg['departure_time'], '%H:%M')
                
                transfer_minutes = int((next_dep - prev_arr).total_seconds() / 60)
                if transfer_minutes < 0:
                    transfer_minutes += 1440
                
                transfers.append({
                    'transfer_station_name': prev_leg['arrival_station_name'],
                    'transfer_station_code': prev_leg['arrival_station_code'],
                    'transfer_minutes': transfer_minutes,
                    'prev_arrival_time': prev_leg['arrival_time'],
                    'next_departure_time': next_leg['departure_time']
                })
        
        total_price = sum(leg['price'] for leg in enriched_legs)
        first_dep = datetime.strptime(enriched_legs[0]['departure_time'], '%H:%M')
        last_arr = datetime.strptime(enriched_legs[-1]['arrival_time'], '%H:%M')
        
        total_duration = int((last_arr - first_dep).total_seconds() / 60)
        if total_duration < 0:
            total_duration += 1440
        
        return jsonify({
            'success': True,
            'data': {
                'legs': enriched_legs,
                'transfer_count': len(enriched_legs) - 1,
                'transfers': transfers,
                'total_duration_minutes': total_duration,
                'total_price': round(total_price, 2),
                'first_departure_time': enriched_legs[0]['departure_time'],
                'last_arrival_time': enriched_legs[-1]['arrival_time'],
                'is_direct': len(enriched_legs) == 1
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取路线详情失败'}), 500
