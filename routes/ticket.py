import json
from datetime import datetime, date
from urllib.parse import unquote
from flask import Blueprint, request, jsonify
from sqlalchemy.orm import aliased
from models import db, Station, Train, TrainSchedule, DailySchedule, Seat, Order
from utils import (
    validate_station_code,
    validate_train_number,
    validate_date_format,
    validate_time_format,
    search_transfer_tickets,
    MIN_TRANSFER_MINUTES,
    MAX_TRANSFER_COUNT,
    logger,
    APIError,
    log_exception,
    api_error_response,
    handle_api_route
)

ticket_bp = Blueprint('ticket', __name__)

@ticket_bp.route('/stations', methods=['GET'])
@handle_api_route
def get_stations():
    keyword = request.args.get('keyword', '').strip()
    logger.debug(f"获取站点列表 - 关键词: {keyword}")
    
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
    logger.info(f"获取站点列表成功 - 数量: {len(stations)}")
    
    return jsonify({
        'success': True,
        'data': [station.to_dict() for station in stations]
    })

@ticket_bp.route('/search', methods=['GET'])
@handle_api_route
def search_tickets():
    departure_station_code = request.args.get('departure_station_code', '').strip().upper()
    arrival_station_code = request.args.get('arrival_station_code', '').strip().upper()
    travel_date = request.args.get('travel_date', '').strip()
    train_number = request.args.get('train_number', '').strip().upper()
    departure_time_start = request.args.get('departure_time_start', '').strip()
    departure_time_end = request.args.get('departure_time_end', '').strip()
    
    logger.debug(f"查询车票 - 出发站: {departure_station_code}, 到达站: {arrival_station_code}, 日期: {travel_date}")
    
    if not departure_station_code or not arrival_station_code or not travel_date:
        logger.warning("查询车票失败 - 缺少必要参数")
        return api_error_response('出发站、到达站和日期为必填项', 400, 'MISSING_PARAMS')
    
    valid, msg = validate_station_code(departure_station_code)
    if not valid:
        logger.warning(f"查询车票失败 - 出发站代码无效: {departure_station_code}")
        return api_error_response('出发站' + msg, 400, 'INVALID_STATION_CODE')
    
    valid, msg = validate_station_code(arrival_station_code)
    if not valid:
        logger.warning(f"查询车票失败 - 到达站代码无效: {arrival_station_code}")
        return api_error_response('到达站' + msg, 400, 'INVALID_STATION_CODE')
    
    if departure_station_code == arrival_station_code:
        logger.warning("查询车票失败 - 出发站和到达站相同")
        return api_error_response('出发站和到达站不能相同', 400, 'SAME_STATION')
    
    valid, msg = validate_date_format(travel_date)
    if not valid:
        logger.warning(f"查询车票失败 - 日期格式无效: {travel_date}")
        return api_error_response(msg, 400, 'INVALID_DATE')
    
    if train_number:
        valid, msg = validate_train_number(train_number)
        if not valid:
            logger.warning(f"查询车票 - 车次号格式无效: {train_number}, 忽略该条件")
            train_number = ''
    
    if departure_time_start:
        valid, msg = validate_time_format(departure_time_start)
        if not valid:
            logger.warning(f"查询车票 - 出发时间开始格式无效: {departure_time_start}")
            departure_time_start = ''
    
    if departure_time_end:
        valid, msg = validate_time_format(departure_time_end)
        if not valid:
            logger.warning(f"查询车票 - 出发时间结束格式无效: {departure_time_end}")
            departure_time_end = ''
    
    departure_station = Station.query.filter_by(station_code=departure_station_code, is_active=True).first()
    arrival_station = Station.query.filter_by(station_code=arrival_station_code, is_active=True).first()
    
    if not departure_station or not arrival_station:
        logger.warning(f"查询车票失败 - 站点不存在: 出发站={departure_station_code}, 到达站={arrival_station_code}")
        return api_error_response('无效的站点代码', 400, 'STATION_NOT_FOUND')
    
    try:
        travel_date_obj = datetime.strptime(travel_date, '%Y-%m-%d').date()
    except ValueError as e:
        logger.warning(f"查询车票失败 - 日期解析错误: {str(e)}")
        return api_error_response('日期格式错误，请使用YYYY-MM-DD格式', 400, 'DATE_PARSE_ERROR')
    
    dep_alias = aliased(Station, name='dep_alias')
    arr_alias = aliased(Station, name='arr_alias')
    
    query = db.session.query(
        TrainSchedule, DailySchedule, Train, dep_alias, arr_alias
    ).join(
        DailySchedule, TrainSchedule.id == DailySchedule.schedule_id
    ).join(
        Train, TrainSchedule.train_id == Train.id
    ).join(
        dep_alias, TrainSchedule.departure_station_id == dep_alias.id
    ).join(
        arr_alias, TrainSchedule.arrival_station_id == arr_alias.id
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
    
    logger.info(f"查询车票成功 - 找到 {len(ticket_list)} 条结果")
    
    return jsonify({
        'success': True,
        'data': ticket_list,
        'count': len(ticket_list)
    })

@ticket_bp.route('/daily_schedule/<int:daily_schedule_id>/available_seats', methods=['GET'])
@handle_api_route
def get_available_seats(daily_schedule_id):
    logger.debug(f"获取座位信息 - 班次ID: {daily_schedule_id}")
    
    if daily_schedule_id < 1:
        logger.warning(f"获取座位信息失败 - 班次ID无效: {daily_schedule_id}")
        return api_error_response('无效的班次ID', 400, 'INVALID_ID')
    
    daily_schedule = DailySchedule.query.get(daily_schedule_id)
    if not daily_schedule:
        logger.warning(f"获取座位信息失败 - 班次不存在: {daily_schedule_id}")
        return api_error_response('未找到对应的班次信息', 404, 'SCHEDULE_NOT_FOUND')
    
    if daily_schedule.is_cancelled:
        logger.warning(f"获取座位信息失败 - 班次已取消: {daily_schedule_id}")
        return api_error_response('该班次已取消', 400, 'SCHEDULE_CANCELLED')
    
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
    
    logger.info(f"获取座位信息成功 - 可用座位数: {len(seats)}")
    
    return jsonify({
        'success': True,
        'data': {
            'daily_schedule_id': daily_schedule_id,
            'total_available': len(seats),
            'available_seats_by_type': list(seats_by_type.values()),
            'all_available_seats': [seat.to_dict() for seat in seats]
        }
    })

@ticket_bp.route('/train/<string:train_number>/timetable', methods=['GET'])
@handle_api_route
def get_train_timetable(train_number):
    train_number = train_number.strip().upper()
    logger.debug(f"获取时刻表 - 车次: {train_number}")
    
    valid, msg = validate_train_number(train_number)
    if not valid:
        logger.warning(f"获取时刻表失败 - 车次号无效: {train_number}")
        return api_error_response(msg, 400, 'INVALID_TRAIN_NUMBER')
    
    train = Train.query.filter_by(train_number=train_number, is_active=True).first()
    if not train:
        logger.warning(f"获取时刻表失败 - 车次不存在: {train_number}")
        return api_error_response('未找到该车次', 404, 'TRAIN_NOT_FOUND')
    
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
    
    logger.info(f"获取时刻表成功 - 车次: {train_number}, 站点数: {len(timetable)}")
    
    return jsonify({
        'success': True,
        'data': {
            'train_number': train.train_number,
            'train_type': train.train_type,
            'timetable': timetable
        }
    })

@ticket_bp.route('/daily_schedule/<int:daily_schedule_id>/availability', methods=['GET'])
@handle_api_route
def check_availability(daily_schedule_id):
    logger.debug(f"检查余票 - 班次ID: {daily_schedule_id}")
    
    if daily_schedule_id < 1:
        logger.warning(f"检查余票失败 - 班次ID无效: {daily_schedule_id}")
        return api_error_response('无效的班次ID', 400, 'INVALID_ID')
    
    daily_schedule = DailySchedule.query.get(daily_schedule_id)
    if not daily_schedule:
        logger.warning(f"检查余票失败 - 班次不存在: {daily_schedule_id}")
        return api_error_response('未找到对应的班次信息', 404, 'SCHEDULE_NOT_FOUND')
    
    available_count = Seat.query.filter_by(
        daily_schedule_id=daily_schedule_id,
        is_available=True
    ).count()
    
    logger.info(f"检查余票成功 - 班次ID: {daily_schedule_id}, 可用座位: {available_count}")
    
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

@ticket_bp.route('/transfer/search', methods=['GET'])
@handle_api_route
def search_transfer():
    departure_station_code = request.args.get('departure_station_code', '').strip().upper()
    arrival_station_code = request.args.get('arrival_station_code', '').strip().upper()
    travel_date = request.args.get('travel_date', '').strip()
    max_transfers = request.args.get('max_transfers', str(MAX_TRANSFER_COUNT)).strip()
    earliest_departure = request.args.get('earliest_departure', '').strip()
    
    logger.debug(f"查询中转票 - 出发站: {departure_station_code}, 到达站: {arrival_station_code}, 日期: {travel_date}")
    
    if not departure_station_code or not arrival_station_code or not travel_date:
        logger.warning("查询中转票失败 - 缺少必要参数")
        return api_error_response('出发站、到达站和日期为必填项', 400, 'MISSING_PARAMS')
    
    valid, msg = validate_station_code(departure_station_code)
    if not valid:
        logger.warning(f"查询中转票失败 - 出发站代码无效: {departure_station_code}")
        return api_error_response('出发站' + msg, 400, 'INVALID_STATION_CODE')
    
    valid, msg = validate_station_code(arrival_station_code)
    if not valid:
        logger.warning(f"查询中转票失败 - 到达站代码无效: {arrival_station_code}")
        return api_error_response('到达站' + msg, 400, 'INVALID_STATION_CODE')
    
    if departure_station_code == arrival_station_code:
        logger.warning("查询中转票失败 - 出发站和到达站相同")
        return api_error_response('出发站和到达站不能相同', 400, 'SAME_STATION')
    
    valid, msg = validate_date_format(travel_date)
    if not valid:
        logger.warning(f"查询中转票失败 - 日期格式无效: {travel_date}")
        return api_error_response(msg, 400, 'INVALID_DATE')
    
    try:
        max_transfers_int = int(max_transfers)
        if max_transfers_int < 0 or max_transfers_int > 3:
            logger.warning(f"查询中转票 - 最大换乘次数无效: {max_transfers}, 使用默认值 {MAX_TRANSFER_COUNT}")
            max_transfers_int = MAX_TRANSFER_COUNT
    except ValueError:
        logger.warning(f"查询中转票 - 最大换乘次数格式无效: {max_transfers}")
        max_transfers_int = MAX_TRANSFER_COUNT
    
    if earliest_departure:
        valid, msg = validate_time_format(earliest_departure)
        if not valid:
            logger.warning(f"查询中转票 - 最早出发时间格式无效: {earliest_departure}")
            earliest_departure = None
    
    dep_station = Station.query.filter_by(station_code=departure_station_code, is_active=True).first()
    arr_station = Station.query.filter_by(station_code=arrival_station_code, is_active=True).first()
    
    if not dep_station or not arr_station:
        logger.warning(f"查询中转票失败 - 站点不存在: 出发站={departure_station_code}, 到达站={arrival_station_code}")
        return api_error_response('无效的站点代码', 400, 'STATION_NOT_FOUND')
    
    try:
        travel_date_obj = datetime.strptime(travel_date, '%Y-%m-%d').date()
    except ValueError as e:
        logger.warning(f"查询中转票失败 - 日期解析错误: {str(e)}")
        return api_error_response('日期格式错误，请使用YYYY-MM-DD格式', 400, 'DATE_PARSE_ERROR')
    
    logger.info(f"开始查找中转路径 - 出发站: {dep_station.station_name}, 到达站: {arr_station.station_name}")
    
    transfer_paths = search_transfer_tickets(
        departure_station_code=departure_station_code,
        arrival_station_code=arrival_station_code,
        travel_date=travel_date_obj,
        max_transfers=max_transfers_int,
        earliest_departure=earliest_departure
    )
    
    t_dep_alias = aliased(Station, name='t_dep_alias')
    t_arr_alias = aliased(Station, name='t_arr_alias')
    
    direct_query = db.session.query(
        TrainSchedule, DailySchedule, Train, t_dep_alias, t_arr_alias
    ).join(
        DailySchedule, TrainSchedule.id == DailySchedule.schedule_id
    ).join(
        Train, TrainSchedule.train_id == Train.id
    ).join(
        t_dep_alias, TrainSchedule.departure_station_id == t_dep_alias.id
    ).join(
        t_arr_alias, TrainSchedule.arrival_station_id == t_arr_alias.id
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
    
    logger.info(f"查询中转票成功 - 直达: {len(direct_paths)}, 中转: {len(transfer_paths)}, 总计: {len(all_transfers)}")
    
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

@ticket_bp.route('/transfer/route/<path:route_key>', methods=['GET'])
@handle_api_route
def get_transfer_route_detail(route_key):
    logger.debug(f"获取中转路线详情 - 路由键: {route_key[:100]}...")
    
    try:
        decoded_key = unquote(route_key)
        route_data = json.loads(decoded_key)
    except Exception as e:
        logger.warning(f"获取中转路线详情失败 - 路由键解析错误: {str(e)}")
        return api_error_response('无效的路线数据', 400, 'INVALID_ROUTE_KEY')
    
    if not isinstance(route_data, list) or len(route_data) == 0:
        logger.warning("获取中转路线详情失败 - 路线数据为空或格式错误")
        return api_error_response('无效的路线数据', 400, 'INVALID_ROUTE_DATA')
    
    enriched_legs = []
    for idx, leg in enumerate(route_data):
        daily_schedule_id = leg.get('daily_schedule_id')
        if not daily_schedule_id:
            logger.warning(f"获取中转路线详情 - 第 {idx+1} 段缺少 daily_schedule_id")
            continue
        
        daily_schedule = DailySchedule.query.get(daily_schedule_id)
        if not daily_schedule:
            logger.warning(f"获取中转路线详情 - 第 {idx+1} 段班次不存在: {daily_schedule_id}")
            continue
        
        schedule = daily_schedule.schedule
        if not schedule:
            logger.warning(f"获取中转路线详情 - 第 {idx+1} 段车次不存在")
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
        logger.warning("获取中转路线详情失败 - 未找到有效的路线")
        return api_error_response('未找到有效的路线', 404, 'ROUTE_NOT_FOUND')
    
    transfers = []
    if len(enriched_legs) > 1:
        for i in range(len(enriched_legs) - 1):
            prev_leg = enriched_legs[i]
            next_leg = enriched_legs[i + 1]
            
            try:
                prev_arr = datetime.strptime(prev_leg['arrival_time'], '%H:%M')
                next_dep = datetime.strptime(next_leg['departure_time'], '%H:%M')
                
                transfer_minutes = int((next_dep - prev_arr).total_seconds() / 60)
                if transfer_minutes < 0:
                    transfer_minutes += 1440
            except (ValueError, KeyError):
                logger.warning(f"获取中转路线详情 - 计算换乘时间失败")
                transfer_minutes = 0
            
            transfers.append({
                'transfer_station_name': prev_leg['arrival_station_name'],
                'transfer_station_code': prev_leg['arrival_station_code'],
                'transfer_minutes': transfer_minutes,
                'prev_arrival_time': prev_leg['arrival_time'],
                'next_departure_time': next_leg['departure_time']
            })
    
    total_price = sum(leg['price'] for leg in enriched_legs)
    
    try:
        first_dep = datetime.strptime(enriched_legs[0]['departure_time'], '%H:%M')
        last_arr = datetime.strptime(enriched_legs[-1]['arrival_time'], '%H:%M')
        
        total_duration = int((last_arr - first_dep).total_seconds() / 60)
        if total_duration < 0:
            total_duration += 1440
    except (ValueError, KeyError):
        total_duration = 0
    
    logger.info(f"获取中转路线详情成功 - 段数: {len(enriched_legs)}, 换乘: {len(transfers)}")
    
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
